# Security

khvcemu runs code from the game files you point it at, inside an emulated ARM
CPU. It never executes that code on your real CPU, but treat game dumps from
sources you don't trust with the usual care.

**Save states are Python pickles.** Since 0.2.3, loading a `.khs` file refuses
anything that names something other than the game's own objects, numpy arrays
and plain containers, so a state can no longer start a program by itself. A
pickle loader is still a large surface: only load save states you made
yourself, never ones from someone else. (khvcemu's own `states/` folder is
safe.)

To report a vulnerability, email **khrecast@gmail.com**. Please don't open a
public issue for it. This is a small volunteer project, so expect a reply in
days rather than hours.
