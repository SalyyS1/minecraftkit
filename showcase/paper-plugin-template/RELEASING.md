# Release checklist

1. Set `version` in `gradle.properties`. Breaking change: first number. New feature: second. Fix: third.
2. Write what changed for server owners in `CHANGELOG.md`. Say so if they must edit their config.
3. `./gradlew clean build` passes without warnings.
4. `./gradlew runServer`, then on that server:
   - the plugin enables without a warning in the log;
   - every command works for a player, for the console, and is refused without its permission;
   - reload works with a valid config and keeps the old settings with a broken one;
   - `stop` finishes without an error.
5. Copy a data folder from the previous version into `run/plugins/` and start again. Old configs must still load.
6. Commit, then push the tag: `git tag v0.1.0 && git push origin v0.1.0`.
7. GitHub Actions builds, tests and creates a **draft** release with the jar and `SHA256SUMS`.
8. Download the jar from the draft, start it on a clean server once, then publish the draft.
9. Upload that same file to Hangar or Modrinth. Do not build again: the checksum should match everywhere.
