# Release notes

The first version listed here is the one PlayHub shows and releases, see "Releases" in the main README.

## 2.0.0 (2026-12-28)

The first numbered release. From now on, click the version at the top of the page to see what changed.

### New

- **92 games**, from Rust, Valheim and Counter-Strike 2 to Factorio, each with its own settings and icon.
- **Kubernetes**: game servers can run in a cluster as well as on one machine with Docker.
- **Sign in with any OpenID Connect provider**, such as Google or Authentik. This replaces Firebase.
- **Release notes**: this window.

### Fixed

- A server no longer stays on "starting", "stopping" or "updating" forever when PlayHub is interrupted. After a minute or two it shows its real state, and what to do next.
- When new settings couldn't be applied, you can save them again without changing one first.
- With Docker Compose, stopping PlayHub with `docker compose down` no longer loses the list of servers.

### If you host PlayHub with Docker Compose

- Run `./move-database.sh` once before you start this version. It moves the database into a volume of its own; PlayHub doesn't start until that is done.
- Add the new variables from `default.env` to your `.env`. The [README](https://github.com/XarosElite/playhub#upgrading) explains every step.
