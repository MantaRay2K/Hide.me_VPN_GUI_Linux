# Roadmap

Every idea and to-do for hide.me VPN GUI lives here. `[ ]` means still to do. When something is finished it
gets ticked, crossed out and tagged with the version it was added in, for example `- [x] ~~Idea~~ (v1.3)`.

> For Claude: when asked what to do next, read this file and ignore everything that is ticked.

## Next: 2.x

The UI gets a new design with more space for the globe map. Everything that was left over from 1.x moves here.

- [ ] New UI design with more room for the globe
- [ ] Option: show the exit IPs (IPv4 and IPv6)
- [ ] A timer showing how long the VPN has been on
- [ ] Options window for the hide.me CLI settings
- [ ] Retro demoscene demo in the About window (code graphics and music), with greetings to fellow programmers and groups
- [ ] Sound effects for certain tasks

## 2.0 (the big one)

- [ ] Animated dotted globe (QPainter + numpy, Natural Earth data) showing the exit country: amber while connecting, green when connected
- [ ] Maybe: tray icon or Plasma widget
- [ ] Maybe: a theme inspired by the hide.me desktop app (Windows-app style)
- [ ] Update the wiki (it is only updated on special releases like 2.0)
  - Wiki note (languages): the first time a real translation file is added, an installed custom password window shows as "outdated" in About. One click on Update, with your password, adds the translation. (The password window and the menu entry use the language of the computer, not the one chosen in the app.)

## 2.x

- [ ] Install the hide.me CLI with the press of a button (the "hide.me CLI not found" window already shows the install command)

## Done

- [x] ~~Remove the Flatpak from everywhere: the `flatpak/` folder, the Flatpak mode, its tests and docs~~ (v1.5, started in the internal 1.4)
- [x] ~~Split the code into modules in `data_hm_vpn/`~~ (v1.5, started in the internal 1.4)
- [x] ~~Multi-language framework: language menu with flags, text files in `data_hm_vpn/locale/`, real Greek and Hungarian~~ (v1.5)
- [x] ~~At start, check that the hide.me CLI program is installed, and warn the user if it is missing~~ (v1.5)
- [x] ~~Option: check for updates when the app starts, and warn with the same pop-up window as clicking the version number~~ (v1.5)
- [x] ~~Save the built-in log to a file (now `hideme-vpn-gui.log`, always on, with exact date and time)~~ (v1.5)
- [x] ~~README top picture `readme_img.png`, made by the user, without a version number~~ (v1.5)
- [x] ~~Favorites (up to 5, ★ on each row) and Recent (last 5 connected countries) tabs~~ (v1.3)
- [x] ~~Discord and Reddit marks per country~~ (v1.3)
- [x] ~~Themed connecting window with flag and progress ring, open until the command finishes~~ (v1.3)
- [x] ~~Custom password message through a polkit policy and a small root helper, one-time install~~ (v1.3; KDE always shows its own lock icon)
- [x] ~~README: new top picture, hide.me CLI install steps, AppImage "Is executable" in the file manager~~ (v1.3)
