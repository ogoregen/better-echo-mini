# better-echo-mini

A black and white theme for the Snowsky Echo Mini, redrawing the stock cassette as a more realistic one. [Demo](https://ogoregen.github.io/better-echo-mini/demo.html)

- Reels at a real cassette's hub positions
- Tape winds across the window as the song plays, replacing the progress bar
- Volume shown by the tape, out of 120
- Format, quality, favorite, play mode and battery in the status bar
- Cassette menu with the section icon in the window
- Flat gray selection, redrawn icons and settings controls
- Boot, charging, USB, clock and update screens to match
- Ark Pixel font throughout
- Red only for things that are live
- Lighter than stock: the reels redraw a third of the pixels per frame, and nothing redraws more often

Replaces Midnight Black and Cherry Blossom. Firmware V4.0.0, 8GB model only.

## Build

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./build.sh path/to/HIFIEC40.IMG
```

Takes FiiO's stock V4.0.0 image (not included) and writes a checked `build/HIFIEC40.IMG`.

## Install

Modified firmware, at your own risk. Updating may wipe the internal storage, so back up your music first.

1. Charge the player and take out the SD card.
2. Copy `build/HIFIEC40.IMG` to the root of the internal storage.
3. Eject and restart. The update runs on its own.
4. Pick Midnight Black in System Settings > Interface Style.

To go back, do the same with FiiO's stock `HIFIEC40.IMG`.

## License

[MIT-0](LICENSE). [Ark Pixel](https://github.com/TakWolf/ark-pixel-font) font by TakWolf, [SIL OFL 1.1](fonts/OFL.txt).
