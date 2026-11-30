# better-echo-mini

A better casette theme for FiiO Snowsky Echo Mini. [Demo](https://ogoregen.github.io/better-echo-mini/)

[<img src="player.gif" width="300" alt="Player screen">](https://ogoregen.github.io/better-echo-mini/)

- Realistic casette reels with spools indicating track progress
- All views redesigned
- All icons redrawn
- Font replaced with Ark Pixel
- No added performance cost

Replaces Midnight Black and Cherry Blossom. Firmware V4.0.0, 8GB model

## Build

```
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
./build.sh path/to/HIFIEC40.IMG
```

Takes FiiO's stock V4.0.0 image (not included) and writes a checked `build/HIFIEC40.IMG`.

Accent color: append `gold`, `blue`, `pink` or a hex code to the build command, default red

## Install

Modified firmware, at your own risk. Updating may wipe the internal storage, so back up your music first.

1. Charge the player and take out the SD card.
2. Copy `build/HIFIEC40.IMG` to the root of the internal storage.
3. Eject and restart.

## License

[MIT-0](LICENSE). [Ark Pixel](https://github.com/TakWolf/ark-pixel-font) font by TakWolf, [SIL OFL 1.1](fonts/OFL.txt).
