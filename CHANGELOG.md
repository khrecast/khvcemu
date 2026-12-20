# Changelog

## Unreleased

### Added
- **Play with translated game text (computer versions).** Options has a new "Game text" box: choose a folder of translated
  copies of the game's text files and the game reads them instead of its own, which stay as they are. World times, the
  Summary numbers and score sharing keep working, and a save state made in one language loads in the other. A folder that
  does not fit the game's files is refused with a notice and the game starts in English. Command line: `--language-dir`.

## 0.2.3 (2026-12-10)

### Fixed
- **Loading an older save state first, or reloading again and again within a few seconds, no longer hides a retry.**
  Such a run stays off the shared leaderboard and says so; Continue still shares.
- **One sender can no longer stop everybody's shared scores.** One address or home could fill the day's limit so no score was stored, or block other players' run times
  for a week, and two scores sent at once could both get past the ten-minute limit. Each address may now have 20 scores stored a day, an IPv6 home counts as one address (its /56 prefix), the limit for all worlds together rose from 200 to 1,000 a day, and the replay check now looks only at scores from installers before 0.2.0. (Server change; live once the Worker is deployed.)
- **A save state from someone else can no longer run programs on your computer or phone.** Loading a state now refuses
  one that names anything besides the game's own objects and picture data, and the game's files can no longer be read or
  written outside its own folder.
- **A score the shared leaderboard did not answer is no longer lost without a word.** Re:Cast tries once more with a
  longer wait, and if there is still no answer it says "Score may not be shared: the shared leaderboard did not answer
  in time"; the score stays on your own table.
- **Runs without a game window no longer collect "Score not shared" messages without end.** The benchmarks, tools and
  tests never show them, so only the newest four are kept; the game log still lists every one.

## 0.2.2 (2026-12-02)

### Fixed
- **Continuing from your newest save state no longer keeps a run off the shared leaderboard.** Since 0.2.0, loading
  any save state, the autosave and the launcher's Continue included, kept the run off the shared leaderboard without
  saying so, which is why no score had been stored since early November. Now only going back to an earlier state,
  or reloading a state to retry after playing on for more than about 10 seconds, does. Runs already marked under the
  old rule can be shared again, and a finished run can be posted after quitting at the score prompt and continuing
  (the "finished" mark now survives quitting).
- **A score that is not shared now says why.** The game window shows a short message (the Android app a toast) and the
  game log says the same, for a run that went back to an earlier save state, a run that was not timed, and a score that
  is not higher than one already sent. Before, the refusal was silent and the game showed a rank as if the score
  were stored.

## 0.2.1 (2026-11-28)

### Added
- **Game controllers on PC.** An Xbox, PlayStation, Switch Pro or other controller works in the game window as soon
  as it is plugged in, next to the keyboard, with the Android app's layout: D-pad or left stick to move, A action,
  B back, X magic, Y status and items, the shoulder buttons and triggers (and Start) for the softkeys, and Back to
  quit (it asks first, and A or B answers). The buttons go by position, so the bottom button is always Action.
  Unplugging a controller lets go of whatever it held. The README and the website's Controls box list the buttons.
- **`tools/journal.py`** lists the Jiminy's Journal posts without a reply and saves a public reply under one,
  through wrangler, like the admin page's "Save reply" (no admin key; never reads email addresses).
- **The leaderboard counts the scores that reach it.** A refused score (too short a run, a repeat, a second one
  within 10 minutes) is answered as if it were stored, so the player never sees an error, but that also meant a
  quiet board could not be told apart from scores being turned away. The server now keeps a daily count of the
  scores that arrive, by what happened to each (stored, or the reason it wasn't) and the kind of device it came
  from, and nothing else about them. `tools/site_stats.py` shows them under "Scores sent from the game". Live since
  2026-11-28.
- **The website is ready for search engines and link previews.** Every page has its own title, description and
  one address, and www.khrecast.com now goes to khrecast.com, so searches find one copy of each page. A link
  shared on Discord, Reddit, X or Bluesky shows a picture, a title and a description. The site also has a sitemap,
  a robots.txt, a "That page isn't here" page with the site's menu for mistyped addresses, and caching and
  safety headers. Live since 2026-11-12 (the site and the www redirect, `site-deploy/www/`).

### Changed
- **Android: four touch layouts, lined up on grids, and two thumbs is the default.** The controls now sit on grids of
  equal square cells, so the keys are bigger and line up with their neighbors, and sideways the arrows are at the left
  instead of everything being at the right.
  - **A: two thumbs** (the new default). Sideways it is a split layout: Magic, up, left and Status at the left, Action, right
    and down at the right. Upright, two rows: forward over back, Magic over Status, and Action over the turn keys.
  - **B: the cross** (the old default). The arrow cross at the left, and Action with Magic and Status at the right.
  - **C: one thumb (the d-pad)**, unchanged.
  - **D: an analog stick** (new). Push it the way you want to go; it presses the arrows, diagonals included.

  A layout chosen before is kept under its new letter (the cross is now B, two thumbs A). Controls a player had moved or
  resized in the cross or two thumbs start again from the new places (old positions were relative to the old defaults).
- **Android: the menu names are easier to read.** The names on the app's buttons and headings (Play from the title
  screen, Game files, Start at a world...) are drawn in the Kingdom Hearts menu font, which runs some letters together
  (the l and a of "Play", the t and i of "title", the l and e of "files"). They now have a pixel between letters and a
  narrower space between words, so they are less than 10% wider than before (`tools/make_tab_labels.py`). The desktop
  launcher's tabs, the website menu and the first-run question are unchanged.
- **Starting at the Castle gives the stats of a player arriving from Agrabah.** The dump's Castle starting save came
  from someone's own game at level 9 with 517 EXP, and level 9 is where EXP seems to stop counting, so a run started
  there finished at about 51,000 to 52,000 points, above every run that reached the Castle by playing (about 37,000 to
  47,000). "Start at a world" (and `--start castle`) now begins at level 6 with 240 EXP, 75 Munny, Health 7,
  Strength 3 and Defense 3, 2 Potions and 2 Ethers, close to what the leaderboard's Agrabah finishers had. Scores
  already on the board are unchanged.

### Fixed
- **Starting at the Castle: the first drawbridge can be crossed.** The drawbridge only drops to magic, but the
  dump's Castle starting save gives Sora no spells, so "Start at a world" (and `--start castle`) left you stuck
  there; a full playthrough was fine because Sora arrives with Blizzard and Fire. The four characters before the
  world name in `savegame.dat` turned out to be spells, not a progress code ("1101": Fire and Blizzard), and
  starting at a world now gives the spells the earlier worlds hand out (`chapters.starting_save`). The Island and
  Agrabah saves were already right.

## 0.2.0 updates (2026-11-02 to 2026-11-06, all still numbered 0.2.0)

### Added
- **Android 0.2.0: more phones.** The app now runs on Android 7 or newer (it needed 8), on phones that use 16 KB
  memory pages (newer Pixels and Samsungs), and on 64-bit Intel and AMD machines (Chromebooks and PC Android emulators).
  There are two downloads, both signed with the same key as 0.1.0 so it installs over it and keeps your saves:
  `KH-ReCast-Android.zip` for phones and `KH-ReCast-Android-x86_64.zip` for Chromebooks and emulators
  (`android/tools/make_android_zip.py` packs them). Python is 3.13 now, and the Unicorn library is built in Docker
  (`android/tools/build_unicorn_docker.py`) instead of Termux for the x86_64 build. On the S23 the speed matches 3.12.
  The credits list every program the apps carry, and `KH-ReCast-sources.zip` offers the source code of the GPL and LGPL ones.
  The website has a second Android card and a second download counter (`dl:androidX64`, live after the server is deployed).

### Changed
- **Smaller installers with our own small ffmpeg.** The Windows, Mac and Linux installers used to carry full ffmpeg
  builds from other sites (49 to 105 MB each, some under the GPL, one configured as "nonfree"). They now carry
  the project's own FFmpeg 9.0.2 build with only what Re:Cast uses (the game's sound effects and players' recordings in
  WAV, FLAC, MP3, Ogg, Opus, AAC/M4A, ALAC, AIFF, WMA and WavPack), under the LGPL and with no extra libraries, so the FFmpeg source
  tarball is its complete source and the installers shrink. `python -I tools/build_ffmpeg.py` builds all six.

### Fixed
- **The two Wonderland screenshots were WebP files named .png.** pygame reads either, but a Pillow without WebP support (the
  Android app's) could not, so they are now real PNG files with identical pixels. A test checks every `.png` in the assets.

### New
- **Jiminy's Journal: a public feedback board on the website.** Reviews, ideas, bug reports, complaints, rants,
  Wonderland info or anything else, with an optional nickname, device and version, show on the site at once; an optional
  email address stays private and lets the owner answer. Each entry is emailed to the project inbox (through Cloudflare Email
  Routing; replying to the email answers the poster when they left an address), and the owner replies in public, hides, deletes or marks a bug fixed from a key-protected page. A
  "Heartless defeated" counter and a Squashed badge show fixed bugs.
  Spam is kept out with a hidden field, a minimum time to fill in the form, a link limit, per-address and daily limits,
  and optional Turnstile (`server/feedback.js`, `migrate_003_device_feedback.sql`).
- **Only a better run is shared.** A score goes to the shared leaderboard only when it beats the best this copy has
  already shared for that world (a higher score, or the same score in less time), kept in `playtime.json`.
- **The shared leaderboard knows the device and the date.** Scores carry the kind of device (Windows, Mac, Linux,
  Android) and the Re:Cast version. The leaderboard page shows each score's platform and when it was shared (in the
  visitor's own time zone); the version is kept, not shown. Scores shared before this came from the PC installers and
  say "PC".
- **The server catches replayed runs and floods.** A second score for the same world with exactly the same time within
  a week (what a save state loaded at a Summary sends) is not stored, which also covers installers already out there, and
  at most 200 scores are stored a day.
- **Runs that used a save state are no longer shared.** A score goes to the shared leaderboard only from a run played
  to its Summary screen without loading a save state (autosaves count); loading one, even after the Summary and before
  posting, keeps that score on your own table. The run is still timed and logged, it is just sent without its time, which
  the shared leaderboard does not record. This also stops a score being posted with the time of an older run, and a clear
  from an earlier sitting being posted. A world where a state was loaded and then abandoned stays marked until its next
  Summary. The Online scores box on the Options tab has an info bubble that says so; the README, the server notes and the
  leaderboard page do too. (Found when a state loaded at an Island Summary posted a score with the time of the earlier run.)
- **Android app (sideloaded `.apk`, version 0.1.0).** The game runs on a phone, with full sound, for the first time:
  touch controls in three layouts (a cross, two thumbs, a direction pad; every button movable and resizable), a 2005 flip
  phone mode with a keypad, seven colors and a small bezel, an Action button that shows what it will do, softkeys with the
  game's words, sharp text, the sound screen with mixes and recordings, the Wonderland theme, saves and save states that
  move between the PC and the phone (the same `.khs` files), and a first-start question about sharing high scores (nothing
  is sent until the player says yes). The debug line under the game (frames, fps, faults) now shows only when the game
  stops or hits an error. See `android/NOTES.md`.
- **Website: launched.** The password splash is off, and the Android app is front and
  center, with screenshots of each control style, a download card and install help. The site is now
  several pages with a themed menu. **Main Menu**, **Leaderboard** (with a gold crown sitting on its d) and
  **Download** (with a touch of green and a down arrow before it) are in the KHMenu font, drawn by
  `tools/make_tab_labels.py --site` in finer pixels than the launcher's tabs, so the e and a stay readable; Main Menu opens a list of the Android page and the home page's parts, Help among them. The Download button's arrow bobs down and up while the pointer or keyboard focus is on it (not for visitors whose device asks for less motion). The big arrow in the Download page's title bobs the same way all the time. The home page's title now reads "Play the Kingdom Hearts V CAST Emulator with sound on Android & PC | Re:Cast", and its description also spells the name "VCAST", so searches for "Kingdom Hearts V CAST" and "Kingdom Hearts VCAST" match it.
  **Find Wonderland** is in the storybook Alice font between a heart and a spade, its letters tumbling (and wobbling as the page scrolls, unless the visitor's device asks for less motion) in the Cheshire Cat's
  colors, and **Jiminy's Journal** is a handwritten note (the Caveat font) with a top hat on the J. Both fonts are free
  (SIL Open Font License) and kept on the site itself, so nothing loads from elsewhere. Each of those four pages has its
  menu button, big, as its title. The Find Wonderland page now shows Pablo González's 16-second Wonderland clip,
  the picture of his 24-minute recording and the two stills from his post, unedited, with his
  watermark and a credit line linking his post, and he is in the Credits. The Televo credit now names the Android app's menu too. Help points to the project email and the journal. Download (with the install help and checksums), Find Wonderland, Jiminy's Journal and Android (the app's pictures and features, moved off the home page so its cards no longer sit right above the PC ones) have their own pages,
  sharing `site/site.css` and `site/site.js`, and old links such as `khrecast.com/#download` or `#android` still land on them. The journal's Device field starts blank: it is filled only when a link from an app says which device, never guessed from the browser (a phone visitor writing about the PC version was put down as Android). The Android download is one zip,
  `KH-ReCast-Android.zip`: the signed app, a `KH-ReCast-game` folder with the game files and a README (its checksum is in
  `SHA256SUMS.txt`, and the link in the untracked `site/links.js`). The Wonderland section tells of the recording Pablo
  González showed on X. The leaderboard Worker and `tools/site_stats.py` count Android downloads (`dl:android`), journal entries sent (`click:feedback`), and visits to the new pages (`view:download`,
  `view:journal`, `view:wonderland`, `view:android`; the Android part was a home-page section, `sec:android`, until 2026-11-03); the stats dashboard has an "Other pages opened" section. An old link to a part
  that moved (`#download`, `#feedback`) is not also counted as a home page visit. The menu-font pictures come from
  `python tools/make_tab_labels.py --site`, which writes only the website's labels. The Android pictures are
  retaken at the phone's full resolution (810 px wide instead of 540, the sideways one 1600 instead of 1000, so the text is
  clearer on a phone).
- **A save state that cannot be read is an error message, not a crash.** If loading a state fails while it is
  being read (a damaged file, or one made by a different setup), the game keeps running with nothing changed and says
  "this state cannot be read here". States made on a computer with numpy 2 also load where numpy 1 is installed
  (needed for the Android app; a state made on the phone already loaded on the PC).
- **A steady frame rate.** The game sets the timer for its next frame as the last thing it does in a frame, so on a
  real clock the time a frame took was added to its 30 to 40 ms delay: a PC that could draw 33 frames a second
  showed about 16 (the benchmarks never saw it: they run on a virtual clock that stands still while the game works).
  Re:Cast now holds the game's clock still while it runs a frame and lets it run in real time in between, so the
  frame period is the larger of 40 ms and the PC's own time per frame, and the game's speed is unchanged. Real-time
  frames per second on the development PC, without and with it: title screen 15.8 to 24.6, the Obstacle Course 15.5
  to 24.6, a Castle room 16.6 to 24.9, a fight 11.2 to 18.5, Agrabah's lava cave 11.9 to 19.0 (the game's speed does
  not depend on the frame rate: the same six-second walk ends in the same place at 25, 16 and 14 fps). On by default; a switch
  in **Speed enhancements...** under Options, `--no-frame-lock` on the command line, and `tools/bench_realtime.py` to
  measure it (it can also run with the speed-ups off).
- **Change the game's keys.** The Controls tab's keys (W, A, S, D, Space for the action, F, Z, Q, E and Backspace) are now buttons: click one, press the
  new key. A key already in use is refused with a message, a changed key is starred, Esc cancels, and **Reset game keys**
  puts them back. Letters, space, tab, backspace and `; ' / , . - = `` ` `` can be used; the arrows, Enter and 5 (the action), number keys, F1, F2,
  `[` and `*` keep working, and the F keys and Esc stay Re:Cast's. Saved with the launcher's settings, and passed to the
  game as `--key ACTION=KEY` (for example `--key UP=i`, repeatable). **Restore default settings** does not touch them.
- **Delete a screenshot, and clear the cached music.** The Options tab's screenshot box has a red x under the folder icon:
  it deletes the selected screenshot after asking (on Windows it goes to the Recycle Bin, so it can be restored). The question has a ticked box ("Ask me before
  deleting a screenshot"): unticked and answered Yes, it stops asking (Restore default settings brings it back). If
  Windows refuses (the picture is open in another program, such as Photos), a message says so. The Sound
  tab's Advanced window has **Clear cached music**, with how many rendered tunes are kept and their size; the game renders
  them again the next time it starts. Only the rendered tunes are deleted (and any half-written ones).
- **The Options tab is redesigned, and autosave is split in three.** Settings now sit in boxes (Window, While playing,
  Screenshots, Online scores, Speed) in two columns, and the "Window size note" box and its title are gone: its tip is one
  small gray line under the size choices. Autosave is three separate options, on the Saves tab under the list of states: every N minutes (type the number;
  1 to 120, default 5), when you quit, and at loading screens; F8 in game says which are on. Command line: `--autosave-every MINUTES`
  (0 turns the timed ones off), `--no-autosave-on-quit`, `--no-autosave-on-loading` (`--no-autosave` still turns them all off,
  and a launcher setting from before the split that had autosave off keeps all three off). New: the screenshot box lists the
  pictures in the screenshot folder (newest first, by the time they were taken) with a larger preview of the one selected, and small
  icons instead of text buttons: a folder to choose the folder, a picture to open the selected one and a folder to open the
  folder (double-click opens one). **Restore default settings** resets only the Options tab (an info bubble beside it says so; the window size tip is a bubble too):
  the autosave settings are yours to manage on the Saves tab. The launcher window is about the same height as before (624 px; the Saves tab's list shows six rows with a scroll bar and its preview is a little smaller, so it is no taller than the Sound and Options tabs) and the four website launcher pictures
  were retaken (the site files are changed, not deployed).
- **Agrabah's twangy rhythm part can be heard.** The "parapa pa pa pa" part that lands with the bass is a koto in
  the game's MIDI, and the built-in synth played it as a soft harp that the strings buried (it carried about a tenth
  of the sound between 600 Hz and 2.4 kHz). Banjo, koto, shamisen and sitar (the four picked instruments, GM 104 to
  107) now have their own voice: bright, dry, short, with a pick click. Measured against the authentic recording of
  Agrabah, the whole tune's balance between 300 Hz and 9.6 kHz is much closer (squared error 40 dB to 11 dB), and
  the part now holds between a third and three fifths of the energy from 600 Hz to 4.8 kHz instead of about a tenth.
  Only the koto (GM 107) is used by the game, so no other tune changes; the Harp and guitar slider on the Sound tab
  controls it. Tuned by measurement against the recording (the knobs are the TWANG_ constants in
  `khvcemu/midi_synth.py`).
- **Faster 3D: two speed-ups for the game's 3D engine, same picture.** In memory only, and only when the game
  module is byte for byte the known one. (1) A tighter version of the function that fills a row of a blended or
  see-through polygon pixel by pixel (about half of the game's work in some scenes): same pixels in about half the
  instructions, checked on 3,000 random rows. (2) A cache for the 4x4 matrix inversion the engine repeats hundreds of
  times a frame on a few hundred different matrices: the key is all 17 input words, so an answer is exactly what the
  original would have computed (checked on 1,500 random calls). Every scene measured gives the same picture frame by
  frame with and without them. Real-time factor (1.0 = the 25 fps the game asks for), without and with: a fight 0.70
  to 0.79, Agrabah's lava cave 0.54 to 0.59, a Castle room 0.84 to 1.09, the Island's opening about 0.75 to 0.93. Three
  more (a faster plain fill, a faster texture fill, a floating point shortcut) were built, checked and dropped: they
  cut instructions but not time, or added instructions. The launcher's Options tab has a **Speed enhancements...**
  button that opens a window with a switch and an info bubble (what it does, when to turn it off) for each;
  `--no-speed-patch[=span,matinv]` turns them off on the command line. New tools: `tools/bench_state.py` and
  `tools/profile_state.py` (speed and profile from your own save states), `tools/bench_speed_patches.py`. Needs an
  installer rebuild to ship.
- **Website: the search for Wonderland is now the top goal.** A gold banner above the hero, a "Find Wonderland"
  item first in the menu, and a new section right after the hero ("Do you still have the phone?") with a
  checklist, the phone models and two screenshots; the old section at the bottom is gone. The phone date range is
  now "the V CAST years (2005 to 2012)" on the website and in the README, and the splash screen in the game no
  longer says "since 2007". Needs the website deployed (and an installer rebuild for the splash wording).
- **A stats dashboard button, and more detail in the website counters.** `tools/show_site_stats.bat` opens a page in your browser with the visits per day, time of day, where visitors came from, countries,
  kinds of computer, how far down the page people got, and clicks. The counters now also tally, as separate counts
  kept apart and never stored per visit (on a very quiet day they could still be matched up by eye), each main-page opening's hour, country (Cloudflare's coarse location, no address kept),
  kind of computer and referring website (its name only, from a fixed list), and which section of the page was
  scrolled to. The footer says so. Needs the server and the website deployed.
- **Faster loading: the music is rendered ahead of time.** The built-in synth used to build each tune the
  first time the game played it, which froze the game for about a second or two at the title screen and at
  each world's start (the title tune took 1.9 s). Now all the tunes are rendered in the background as the
  game starts, and kept in an `audio_cache` folder (about 3.5 MB) next to your saves, so from the second
  launch on the title tune is ready in a few milliseconds. The cache is rebuilt by itself when a tune, the
  Sound tab settings or the synth change, and it is safe to delete. The rest of loading is the game's own
  code and is unchanged.
- **The Stop buttons say so.** On the Sound tab, Stop now shows "Music stopped." (or "Nothing is playing.")
  in the line at the bottom of the launcher, and the Wonderland theme's Stop shows "Wonderland theme
  stopped."; before, the line kept saying "Playing...".
- **Anonymous website counters.** The website now counts, per day, how often its pages are opened and
  which buttons are clicked (the downloads per platform, the source and issue links, the soundtrack
  link), so the author can tell whether anyone uses it. No cookies, no addresses, nothing about the
  visitor is kept by the project's server, browsers that send Do Not Track or Global Privacy Control are not
  counted, each count has a daily ceiling, and the footer says what is and is not kept (Cloudflare, which hosts
  the site, still keeps its usual logs).
  `python tools/site_stats.py` shows the totals. Needs one new table on the server
  (`server/migrate_002_site_stats.sql`) and a server and website deploy.
- **Leaderboard score ceiling raised from 250,000 to 1,000,000**, to see how far people get when
  they farm enemy waves for EXP before deciding on lower limits. Needs the server deployed.
- **Leaderboard minimum run times are now set per world** from real first clears: Island 6 minutes,
  Agrabah 10, Castle 8 (all were 3 minutes). Runs under the minimum are still turned away silently.
  Needs the server deployed (`cd server && npx wrangler deploy`).
- **Needs pygame-ce 2.5 or newer** (the dark screen option uses its multi-window support); the
  requirements and package metadata now say so. Without it everything else still works.
- **Autosaves show a small floppy disc** in the bottom-left corner instead of an "Autosaved" message
  across the top, which covered the dialogue now that autosaves are more frequent. Manual saves still
  show their message.
- **Autosave when you enter a new area.** About 3 seconds after a "Loading..." screen ends, the game
  autosaves (not within 30 seconds of the last autosave, only if you have pressed a game key since the last save).
  Saving by hand (F5) no longer restarts the 5-minute autosave timer, which could keep autosaves
  from ever happening for people who save often, and a failed autosave now waits before trying
  again instead of retrying constantly. Still three autosaves kept.
- **"Don't ask me again" for the quit question.** In the "Quit the game?" box, **D** quits and turns the
  question off for good; the Options tab has an "Ask before quitting (Esc / X)" checkbox to turn it back
  on (`--no-quit-prompt` on the command line). Autosave on exit still happens.
- **A paused game says so.** When the game is held still because its window lost focus, the picture
  dims and a "PAUSED - Click the window to continue" box shows, so a paused game never looks frozen.
- **Dark screen option.** The Options tab's "Dark screen" (`--dark-screen`) blacks out the rest of
  the monitor the game window is on, behind the window, for playing without distractions.
  Clicking the black area just brings the game back to the front; minimizing the game removes it;
  the game window's X button still asks "Quit the game?".
- **F12 tells you where the screenshot went.** A small "Saved: ..." message shows at the top of
  the window (or "Screenshot failed"). Screenshots now go to a `khvcemu` folder in your Pictures
  folder by default (the current folder if there is none), and the Options tab has a
  **Screenshots (F12)** folder setting (`--screenshots DIR`); the folder is made if it is missing.
- **The Setup tab checks for the Wonderland theme.** It is optional and not in the game's files,
  so the installers bring it but a copy of the repository does not; Setup now says whether
  `wonderland/Wonderland.flac` (or .mid, .ogg, .wav, .mp3) is in the game folder and where to put
  it, without marking Setup with "(!)". When it is there, a **Play** button and a **Volume** slider
  (0 to 200%) play it in the launcher, and the same volume applies in the game on the Wonderland
  screen (`--wonderland-volume X`, written by the launcher).
- **Website and tools.** The website (live at khrecast.com) gains a "The launcher" section with
  screenshots of the Play, Saves, Options and Sound tabs, a Leaderboard link in its menu, and
  in its music section a link to the soundtrack's audio files on KHInsider, with how to play
  them in the game instead of the built-in synth (Sound tab, Use the recording in the game);
  its source-code and issue links are inactive until the code is published.
  `tools/launcher_screenshots.py` (Windows) retakes the launcher screenshots from a temporary
  profile, so they show no personal paths or settings. `site-deploy/` holds the website's own
  Cloudflare config, kept apart from the leaderboard server's. Until launch the site is behind a
  password splash page ("Coming soon", a Cloudflare Worker, `site-deploy/gate.js`, with tests);
  every other page, picture and the leaderboard page are only served after the password. The website's Controls table now
  has the same twelve entries and keys as the launcher's Controls tab (a test keeps them in
  step), and its "Why is the music a bit odd?" answer was removed. The top menu is a
  "Menu" drop-down button below 1000 px wide (it was hidden on small screens).
- **The launcher's tab names are in the Kingdom Hearts menu font**, blocky like the Re:Cast title:
  drawn small, in silver with a dark outline, then doubled with hard pixel edges, and brighter
  on the selected tab ("Setup (!)" too). The font is KHMenu, recreated by Televo for "Kingdom
  Hearts Re:Collection", now credited on the website, in README and in docs/CREDITS.md; only the
  pictures are included (`khvcemu/assets/tabs/`, made by `tools/make_tab_labels.py`), not the
  font. If the pictures are missing the tabs fall back to plain text.
- **Mixes, saved mixes and your own recordings in the Sound tab.**
  - **Ready-made mixes** to switch between: As tuned (every slider at 100%), More bass, Bright
    and crisp, Big brass, Soft and warm, Quiet background.
  - **Your own mixes:** Save as... keeps the current sliders under a name; a star marks
    favorites, which are listed first; Delete removes one. Moving a slider shows "Custom
    (unsaved)".
  - **Grayed-out sliders look off:** a slider that does not apply (a SoundFont or an in-game
    recording is in use) is dark, a live one is light.
  - **The comparison recording** gets its own volume, and Match sets it to the built-in synth's
    level (done automatically when you choose one; the recordings are often mixed much quieter).
    Match never aims below a standard level, so a recording of a tune the synth renders quietly
    (Swashbuckler's Island) is not left quieter than the others.
    The button of whatever is playing is lit.
  - **Use the recording in the game:** a tune can play your own recording instead of its MIDI
    (`--music-file NAME=PATH`, `--music-file-volume NAME=GAIN`; your file, never bundled). It is
    cut (with a short fade) or padded to the length the MIDI renders to (a looping tune is cut at
    the MIDI's own end, so the start of the recording's next loop is never heard), so everything
    the game times by the tune, its looping, and save states, is unchanged, whatever the
    sliders are set to. A recording made from the same MIDI that starts at the same moment
    should loop seamlessly. Recordings are played at the game's 22.05 kHz mono (stereo is mixed
    down). Volume, mute and Music volume apply; a missing or unreadable file falls back to the
    MIDI (and is tried again once the file is changed).
  - The launcher grows from 595 to about 619 px tall for the extra rows.
- **Punchier Swashbuckler's Island horns, round two.** Measured at the stabs against the
  recording, ours had about 5 dB too little low thump (the timpani under every stab) and about
  6 dB too little bite above 2.4 kHz (a horn note only had eight partials, none above 1.5 kHz).
  The timpani is now twice as loud and rings a little longer, and horns have 20 partials, a
  brighter roll-off and a short bright burst at the start of each note. At the stabs every band
  is now within about 1 dB of the recording except 600 to 1200 Hz, which is still about 3 dB
  heavy (it comes from the strings, not the horns, and was left alone). Other tunes are
  unchanged to within 1%, except the short "bad" jingle (5% quieter). The **Brass and horns**
  and **Drums and timpani** sliders scale it.
- **The title tune's melody no longer clicks.** It sounded like "pop in, pop out" where the
  recording is a smooth, sustained, nearly pure tone that sits at the front. The hammer tick
  that every piano note starts with had 10 to 14 dB more bright energy than the recording in
  the first 40 ms of each melody note; it is now limited to the lower partials and fades above
  500 Hz, the upper partials of high notes fade a little, and the melody range (around 880 Hz)
  is lifted by about 40%. Against the recording the click is within 1 dB, and the overall
  band-by-band fit improved (0.43 to 0.40). The melody is a piano part in the game's file (there
  is no flute in it), so the **Piano** slider controls it, not Flutes and reeds. The lower
  chords keep their tick, which is what rescued the quiet chord of "duh duh di". Measured, not
  heard: the notes' endings ("pop out") were not separately checked.
- **Munny, EXP and Level on the leaderboard, and a top 100.** The game's Summary screen shows
  the Munny, EXP and Level a score is made of (Score = Munny + 100 x EXP). The emulator now
  reads them off that screen as the game draws it, and sends them with the score (`mn`, `ex`,
  `lv`) only if they add up to exactly the score that is being posted. The shared server stores
  them, silently drops a post whose numbers do not add up (a free extra check on top of the
  score ceiling, the minimum run time for each world and the rate limit), and `/top` now returns the best
  100 per world, each with its time, Munny, EXP and Level (older scores show dashes). A new
  page, `site/leaderboard.html`, shows it as one table per world: a scrolling top 100 with a
  fixed header. The database needs `server/migrate_001_stats.sql` run once, and the worker
  deployed; installers built before this keep working and just post without the numbers.
- **A speaker icon when you mute or unmute (F10).** The game is mostly silent apart from a few
  effects and some screens' music, so it was hard to tell whether F10 had done anything. A
  speaker now flashes in the top-right corner for a moment, crossed out in red when sound is
  off and with sound waves when it is back, like the autosave notice.
- **"Auto" window size stops at 2x.** It used to pick the largest window that fits the desktop
  (up to 4x), but the game was made for a tiny phone screen and looks best small. The launcher
  still offers 3 and 4, and the window can be dragged bigger.
- **Restore default settings (Options tab).** One button, with a confirmation, puts the options
  back as they were at the start: window size, text size, mute, hi-res text, picture filter,
  autosave, and score sharing and its address (in case the leaderboard address was mistyped).
  Saves, the game folder and everything on the Sound tab (sliders, mixes, recordings and the
  SoundFont) are left alone.
- **The SoundFont moved to an Advanced... window on the Sound tab.** The window explains what
  a SoundFont is and how to use one: it only does anything when the free `fluidsynth` program
  is installed, which none of the installers include, so its box is grayed out with a note when
  fluidsynth is missing (it used to be accepted and silently ignored).
- **What does not apply is grayed out.** A SoundFont, or a recording used in the game, replaces
  the built-in synth, so while one is in use the instrument and character sliders and the
  mixes are grayed out (Music volume always applies; a recording only for its own tune), and
  the note under the sliders says why.
- **A Sound tab in the launcher for tuning the music.** Sliders for the volume of each
  family of instruments (piano, strings, brass, harp and guitar, bells, flutes, pads, bass,
  drums) and of the music as a whole, and for the character of the sound: piano hammer,
  piano tail, horn note length, bass cut and high-note softening. Pick a tune and press Play
  to hear it in the launcher; while it plays, letting go of a slider plays the change (a tune
  takes a second or two to prepare). 100% everywhere is the sound as tuned, sample for sample. You can also
  choose a recording of a tune (your own file) and switch between it and ours to compare.
  The sliders are saved with the other options and the game uses them when it next starts;
  on the command line they are `--music "piano=0.8,bass_cut=1.5"`. With a SoundFont in use
  (fluidsynth installed), only the music volume applies in game. The tab keeps the launcher the same height.
- **A softer, rounder main-menu tune.** The title music (`training.mid`, which Aid1043's
  restoration calls "Obstacle Course") sounded like pings on every beat, and the quiet chord at
  the end of each "duh duh di" figure was lost. Piano notes now start with a short hammer strike,
  have a rounder tone, and play their top octave (the melody's high doubling) much quieter, the
  way a SoundFont render does; the piano as a whole sits lower, its low notes and low harp
  and guitar notes are lighter (the bass was boomy), and the celesta and pad sit lower too.
  Fitted against that render: the lost chords went from about 60% to 100% of the recording's
  strength, and the bass-to-treble balance is now within about 2 dB of it in every octave
  (it was up to 5.5 dB too bassy). The other tunes were checked for level, not against
  recordings: most are within about 10% of before, Agrabah is about 15% quieter and the short
  "good" jingle about 30% louder, so Castle, Agrabah and the jingles may sound slightly
  different. The Island tune's bass was already a little lighter than its recording and is
  unchanged.
- **Punchier horns in the built-in synth.** The Swashbuckler's Island opening ("BA BA BA... BA!")
  had its horn stabs sitting faded behind the strings. Horn and brass notes now have a shorter
  tail and a quicker settle, and section strings come in faster, so the stabs stand out the way
  they do in a SoundFont render of the same file (measured against one: the stabs' peak over the
  average level went from 1.4x to 2.2x, the reference is 2.0x). The other eight tunes were
  checked for level and length, and are about the same loudness.
- **A game window that opens behind another one pauses too.** Windows only reports losing
  focus, never starting without it, so a window that opened unfocused ran until you clicked it.
  The window now checks once, a second after it opens, and holds the game until you click it.
- **Every finished world is logged to `clear_times.csv`**, not only scores the game posted
  (a run that does not beat your best never offers to post). Rows now say whether they are a
  `clear` or a `post`; an older file is upgraded in place and keeps its rows.
- **The launcher's Saves list highlights the newest save** as you make them, until you pick a
  row yourself; after that your choice is kept.
- **The game pauses when its window loses focus.** Alt-tabbing away or minimizing now holds
  the game still (clock, keys and audio) until you come back, so time away never counts as
  play time or as clear time. Before, only the Esc quit prompt paused it. It is an option: the
  Options tab's "Pause when the window loses focus" (on by default; `--no-focus-pause`).
- **The launcher follows the game's save states live.** Saving a state in the game (F5, or an
  autosave) now shows up in the launcher's Saves list and Continue card within five seconds, or at once when you click the launcher, with
  the slot you picked kept selected. It used to refresh only when the game closed.
- **The launcher is split into tabs** (Play, Saves, Options, Setup, Controls) instead of fold-away
  sections, so the window is about 595 px tall instead of 730 with everything folded and
  1378 with everything open. It reopens on the tab you used last, and opens on Setup, marked
  "Setup (!)", when the game folder or a requirement is missing.
- **Single-file installers for Windows (64-bit and 32-bit), macOS (Apple Silicon and
  Intel) and Linux (x86-64 and ARM64).** `python tools/build_installer.py [--target win32]`
  makes a self-extracting Windows exe (about 56 MB / 43 MB), `python tools/build_mac.py`
  makes zipped macOS apps (about 81 MB / 86 MB) and `python tools/build_linux.py` makes
  self-extracting `.run` files for Linux (about 105 MB / 93 MB), each containing Python,
  the libraries, ffmpeg, khvcemu and the game files. The Windows ones install per user (no administrator rights), add
  Start Menu and desktop shortcuts and an Apps entry, and uninstall cleanly. A `bin`
  folder next to the game is now put on PATH, which is how the bundled ffmpeg is found.
  Both Windows builds were tested on a clean profile with the system Python and ffmpeg
  hidden (the 32-bit one runs under Windows' 32-bit mode). The macOS builds are checked
  for the right CPU in every compiled file but have not been run on a Mac. The Linux
  x86-64 installer was tested in clean Ubuntu 20.04 and Debian 10 containers.
- **Clear times.** The emulator now times each world (`khvcemu/playtime.py`): the game's clock
  while the world is on screen, unaffected by pausing or save states, ended by the Summary
  screen. Scores posted are logged with their time in `clear_times.csv`, and the measured time
  is sent to the shared leaderboard, which turns away runs under a minimum time for the world (Island 6 minutes, Agrabah 10, Castle 8), ranks equal
  scores by the faster time and shows each time on the web page.
- **A public leaderboard on the web page.** The shared leaderboard server gains `GET /top`
  (the best ten scores per world, anonymous), and the page shows them in a Leaderboard
  section. Scores above 250,000 are now refused (the limit was 10,000,000, far too loose).
- **A window icon.** A blue heart (drawn for this project, not taken from the game) shows on
  the launcher and the game window and in the Windows taskbar. `python tools/make_icon.py`
  redraws it.
- **A new look for the launcher.** Dark theme in the game's blue and green, and a
  front card showing where you left off: a snapshot of your newest save, the world
  you are in, and a big **Continue** button that resumes it. "Play from the title
  screen" sits beside it. Game folder, requirements and the save list start folded
  away so the whole window fits on a normal screen. The header shows the Re:Cast
  logo (`khvcemu/assets/recast_logo_lowres_hardpixels.png`), or a text header if that
  file is missing.
- **macOS and Linux launcher scripts:** `Launch khvcemu.command` and
  `launch-khvcemu.sh`, the counterparts of the Windows `.bat`. They find Python
  and tell you how to install tkinter if it is missing. Not yet tried on a Mac or
  a Linux machine.

### Verified
- **A full human playthrough is complete:** the tutorial, the Island, Agrabah and
  the Castle, played by hand to the end in the emulator.

### New
- **Offline high scores.** "Post it to the server and get a ranking?" works
  again: khvcemu answers the game's `rank.php` and `rankex.php` requests from a
  SQLite file (`leaderboard.db`) in the data folder. The Summary shows the
  rank, and the Score screen's Update refreshes the ranks. Implements the
  game's IWeb calls (`web.py`, `leaderboard.py`) and the `STRCHREND` helper.
- **Z opens the Status screen** (health, magic, stats; **Next** lists your
  items, potions and munny). It is an alias for the phone's `0` key, which was
  the only way in and wasn't documented.
- **Picture filters.** Choose how the 176x220 picture is enlarged: crisp
  pixels (the default, unchanged), smooth (bicubic, not blurry), sharp pixels (even-width blocks, best
  at odd window sizes) or Scale2x (rounded edges without blur). `--filter`, the
  launcher's **Picture** option, or F11 in game to cycle through them. Works
  alongside hi-res text.
- The launcher has a **Controls** section listing the in-game and emulator
  keys. Every launcher section (Game folder, Requirements, Controls, Play,
  Options) now folds away when you click its title, and each one remembers
  whether it was left open.
- **An optional shared leaderboard** (`server/`): a small Cloudflare Worker that
  answers the same two requests, so scores can be ranked against other players'.
  Off by default; turn it on in the launcher's Options or with `--leaderboard
  URL`. Scores are always kept offline too and are used whenever the server
  can't be reached. It has no accounts and stores nothing identifying, because
  the game only ever displays a rank number.
- The Download screen (dead episode server) still ends in the game's own
  "network is not available" message.

### Fixed
- **Smooth hi-res text (`--hires-text`) left ghosts behind.** A string the game
  had stopped drawing ("Loading.....", a dismissed dialog) could stay on screen,
  usually as a blocky low-res outline. It happened when the next screen was the
  text's own color where the glyphs had been: they still "matched", so the old
  background was pasted back in glyph shape. A second form showed in the shop:
  after buying a potion, "restores your" from the item description stayed drawn
  over the list's black selection bar. A string is now kept only if its whole box
  still looks exactly the way it did when drawn (the background it was on, with
  the glyphs on top).
- **Renaming or moving the game folder no longer looks like losing your saves.**
  The data folder is named after the game folder; when it holds nothing and
  exactly one other save folder exists, that one is used (nothing is moved or
  copied). With several, khvcemu names them in the log rather than guessing.
- A black console window flashed briefly the first time a sound effect played
  (for example the jump on Action): ffmpeg, used to decode `.pmd` effects, was
  started without hiding its window on Windows.

## 0.2.0: Kingdom Hearts Re:Cast

The project is now **Kingdom Hearts Re:Cast** (`khvcemu`, previously `khemu`).

### Renamed
- Python package `khemu` is now `khvcemu` (`python -m khvcemu`), and the
  per-user folder `~/.khemu` is now `~/.khvcemu`. An existing `~/.khemu` is
  copied over automatically on first run (the old folder is left alone), and
  save states made by the old name still load.

### New
- **Launcher** (`Launch khvcemu.bat` or `python -m khvcemu.launcher`): finds the
  game folder, installs requirements, play / resume a save state / start at a
  world, remembered options.
- **Save states**: F5 save, F9 load, F6/F7 or Shift+1-9 to pick slots 1-9,
  autosave every 5 minutes and on quit (F8 toggles), `--load-state`.
- **Wonderland bridge**: after the Island the game shows its surviving
  Wonderland journal and splash screen (with the Wonderland theme if you
  provide one), two pages about the lost chapter, then continues to Agrabah.
- Esc asks "Quit the game?" before closing.
- WASD for movement, F for magic, Q / E for the softkeys (the original keys
  still work).
- Automatic backups of `savegame.dat`, `replaygame.dat` and `scoredata.dat`
  before they are changed; `--start` warns before replacing a save.

### Fixed
- Sound played twice as fast and an octave high on devices that open a stereo
  mixer (most Windows PCs); music volume was applied twice on repeats.
- Only one MIDI plays at a time, like a phone (the title music no longer plays
  underneath a world's splash tune).
- The HUD emblem showed only its left half.
- A much better built-in MIDI synth (pitch bend, sustain pedal, real
  percussion and instrument voices).

### Changed
- Text is drawn at the phone's 176x220 by default (the smooth hi-res text is
  now the experimental `--hires-text`); the default font is Verdana.

## 0.1.x

First public MVP as `khemu`: boots the game, 3D, audio, chapter flow.
