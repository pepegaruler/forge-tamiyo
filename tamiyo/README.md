# Engine bundle for Tamiyo's Journal

[Tamiyo's Journal](https://github.com/pepegaruler/tamiyos-journal) uses Forge as a rules engine. The full Forge download is about 300 MB; this folder packs only what the plugin needs, about 27 MB, always from the current official Forge, new cards included.

- `bundle.py build`: takes a built Forge and leaves out interface libraries, images, sounds, adventure mode and translations.
- `bundle.py check`: `Check.java` reads every card, loads a position, casts a spell and goes back, once on the full Forge and once on the bundle. The two must say the same.
- `patches/`: changes to Forge, as `git diff` files applied in name order before building. None so far.
- `.github/workflows/tamiyo-bundle.yml`: every Monday, or by hand, builds from `Card-Forge/forge` and publishes a release. If a patch no longer applies, or the check fails, nothing is published and the last release stays. A scheduled workflow only runs from the default branch.

Old releases must stay: every version of the plugin downloads the exact release it was tested with.

By hand, from the root of the repository (JDK 17, Maven, Python 3):

```
mvn -B -DskipTests -Dcheckstyle.skip -pl forge-gui-desktop -am package
python3 tamiyo/bundle.py build . out
python3 tamiyo/bundle.py check . out
```

Each bundle contains `SOURCE.txt` with the Forge commit it was built from. License: GPL-3.0, like Forge.
