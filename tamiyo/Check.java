// SPDX-License-Identifier: GPL-3.0-only
import forge.GuiDesktop;
import forge.StaticData;
import forge.ai.ComputerUtil;
import forge.ai.LobbyPlayerAi;
import forge.ai.simulation.GameSimulator;
import forge.deck.Deck;
import forge.game.*;
import forge.game.card.Card;
import forge.game.player.Player;
import forge.game.player.RegisteredPlayer;
import forge.game.spellability.SpellAbility;
import forge.game.undo.GameMemento;
import forge.game.zone.ZoneType;
import forge.gui.GuiBase;
import forge.item.PaperCard;
import forge.localinstance.properties.ForgePreferences.FPref;
import forge.model.FModel;

import java.util.*;

/**
 * What Tamiyo's Journal needs from Forge: every card can be read, a position can be loaded from text, a spell can be cast
 * and resolved, and a position can be put back. Prints lines "CHECK<tab>...", for bundle.py to compare.
 */
public class Check {
    static void say(String... s) { System.out.println("CHECK\t" + String.join("\t", s).replaceAll("[\\r\\n]+", " ")); }

    static Game empty() {
        List<RegisteredPlayer> ps = new ArrayList<>();
        for (String n : List.of("opponent", "you")) ps.add(new RegisteredPlayer(new Deck()).setPlayer(new LobbyPlayerAi(n, null)));
        GameRules rules = new GameRules(GameType.Constructed);
        Game g = new Game(ps, rules, new Match(rules, ps, "check"));
        g.setAge(GameStage.Play);
        return g;
    }

    static class State extends GameState {
        void load(Game g, String... lines) {
            parse(List.of(lines));
            applyGameOnThread(g);
        }
    }

    public static void main(String[] a) {
        GuiBase.setInterface(new GuiDesktop());
        FModel.initialize(null, p -> {
            p.setPref(FPref.LOAD_CARD_SCRIPTS_LAZILY, false);
            p.setPref(FPref.UI_LANGUAGE, "en-US");
            return null;
        });
        Player owner = empty().getPlayers().get(1);
        List<PaperCard> all = new ArrayList<>(StaticData.instance().getCommonCards().getUniqueCards());
        all.sort(Comparator.comparing(PaperCard::getName));
        int read = 0;
        for (PaperCard pc : all) {
            try {
                Card c = Card.fromPaperCard(pc, owner);
                say("card", c.getName(), c.getType().toString(), c.getSpellAbilities().size() + "/" + c.getTriggers().size() + "/"
                        + c.getStaticAbilities().size() + "/" + c.getReplacementEffects().size() + "/" + c.getKeywords().size());
                read++;
            } catch (RuntimeException | LinkageError e) {
                say("unreadable", pc.getName(), e.toString());
            }
        }
        say(read < 30000 ? "FAILED" : "cards", String.valueOf(read));

        Game g = empty();
        Player opponent = g.getPlayers().get(0), you = g.getPlayers().get(1);
        new State().load(g, "turn=7", "activeplayer=p1", "activephase=MAIN1", "p0life=3", "p0battlefield=Grizzly Bears|Id:1",
                "p1life=20", "p1hand=Lightning Bolt|Id:2", "p1battlefield=Mountain|Id:3;Glorious Anthem|Id:4;Serra Angel|Id:5");
        Card angel = you.getCreaturesInPlay().get(0), bolt = you.getCardsIn(ZoneType.Hand).get(0);
        say(angel.getNetPower() == 5 ? "static effect" : "FAILED static effect", String.valueOf(angel.getNetPower()));
        GameMemento before = new GameMemento.Recorder().captureStandalone(g);
        SpellAbility sa = bolt.getFirstSpellAbility();
        sa.setActivatingPlayer(you);
        boolean cast = ComputerUtil.handlePlayingSpellAbility(you, sa, s -> {
            s.resetTargets();
            s.getTargets().add(opponent);
        });
        GameSimulator.resolveStack(g, opponent);
        say(cast && opponent.getLife() == 0 ? "spell" : "FAILED spell", String.valueOf(opponent.getLife()));
        before.restore();
        say(opponent.getLife() == 3 && you.getCardsIn(ZoneType.Hand).size() == 1 && before.problems.isEmpty() ? "restore" : "FAILED restore",
                String.valueOf(opponent.getLife()), before.problems.toString());
        say("end");
        System.out.flush();
        System.exit(0);
    }
}
