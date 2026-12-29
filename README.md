# AshesLauncher

Release channel for Minecraft Java 1.21.1 mods. Use Java 21, NeoForge 21.1.248 or a compatible later 21.1.x build, and [LDLib2 2.2.53 for NeoForge 1.21.1](https://cdn.modrinth.com/data/B1CBVXHX/versions/Wb3n7vF2/ldlib2-neoforge-1.21.1-2.2.53-all.jar).

## Install or update

[Browse the releases](https://github.com/ashesumod-afk/asheslauncher/releases) or set Arsenal Sync to `ashesumod-afk/asheslauncher`. Arsenal Sync checks the published releases and updates only the project mods you already have. A release may contain only one changed JAR. For a fresh install use the newest published version of each mod you need. Ignore GitHub's automatic source archives.

| Mod | Install on |
| --- | --- |
| LivingLegends (formerly Legendary Arsenal) | Client and server |
| Meadow Market | Client and server |
| Draftstone | Client and server |
| Farming Valley | Client and server when using Farming Valley |
| Loot Studio | Client and server |
| Custom Anvils | Client and server |
| Builder’s Checklist | Client only, with MineColonies and BlockUI |

Back up your world. Close Minecraft and stop the server before replacing active JARs. Keep only one version of each mod. Install LDLib2 on both sides. Use matching versions for the shared mods.

### LivingLegends and mod versions

LivingLegends continues Legendary Arsenal. Arsenal Sync 2.4.2 and later display the new name for the same project. Older copies of Minecraft mods can still show the previous name. Keep the existing JAR filename for compatibility. Install only one copy.

New mod releases use three numbers such as `1.0.0`, `1.0.1` or `1.2.1`. Existing betas remain valid. The app always shows the actual installed version.

### Arsenal Sync updates

On 2.4.1 and earlier versions with in-app updates, open **Settings → Check app version → Update & restart**. Starting with 2.4.2, the app checks at startup and once a minute while running. Use **Update & restart** on the banner, or **Later** to hide that version until you reopen the app. Automatic mod updates can stay off. Keep normal Windows protection enabled.

### Farming Valley

In Arsenal Sync choose **Settings → Check app version → Update & restart**. In [Arsenal Sync 2.2.9 for Windows x64](https://github.com/ashesumod-afk/asheslauncher/raw/refs/heads/main/app/ArsenalSync-2.2.9-Windows-x64.zip) or later, choose **My mods → Download Farming Valley**. A new installation also offers the button in Settings. Pick a local folder such as Downloads. The app opens a new directory with two verified JARs for manual upload. This download needs no token.

The [first release](https://github.com/ashesumod-afk/asheslauncher/releases/tag/arsenal-282c7ada04bd) pairs Farming Valley 1.0.0 with Meadow Market beta.29. Stop the server, close Minecraft and back up your world. Remove the previous Meadow Market JAR and copy both new JARs to the server and each client. Keep Draftstone beta.16, LDLib2 2.2.53, Quality Food 2.4.5 and Cloth Config 15.0.166 installed on both sides. Existing crops keep growing, but unlicensed crops have planting and sale restrictions.

Updating the app or downloading the JARs leaves the server and its published player versions unchanged. Update player launchers and verify the new server installation before publishing the matching player versions in Server Manager. Automatic updates manage installed copies. Servers using the original five shared mods can continue using their existing list.

## Publishing

A push that changes `mods/` on `main` starts [Publish Arsenal mods](https://github.com/ashesumod-afk/asheslauncher/actions/workflows/publish.yml). Only trusted maintainers should have write access. Put the versioned production JARs in that directory, replacing the older versions. Keep one current build of each project mod. Remove embedded source archives before committing. Never commit tokens, private keys or server configuration.

1. Increase each changed mod's version in its NeoForge metadata and filename. New versions use numeric `X.Y.Z` without suffixes or leading zeros. Read the [mod release rules](AGENTS.md) for compatibility details.
2. Run `python3 -I tools/publish.py --check` and `python3 -B tools/test_publish.py` with Python 3.11 or newer. These checks are offline.
3. Commit the changed JARs together. The workflow compares versions with public releases, verifies the uploaded sizes and SHA-256 digests in a draft, then publishes the new files together. Reusing the same version for different bytes stops the release.
4. Check the Actions summary. If a transfer was interrupted, rerun the workflow on the same commit to resume a matching draft. Inspect conflicting drafts before retrying.

This workflow uses GitHub's job token. No personal token or DatHost password is required for Actions. Publishing makes JARs available to players. It does not change any game server.
