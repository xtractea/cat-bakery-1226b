# A Cat Secretly Running a Christmas Bakery

Entry for the make.fun picture contest
`u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf`.
Repository: `xtractea/cat-bakery-1226b`.

`main.py` is a pure Python standard-library program (no Pillow, no other
dependencies). It deterministically paints a 1024×1024 scene into an RGB
buffer with hand-rolled scanline primitives — a big orange tabby in a chef
hat and apron, caught mid-shift behind a flour-dusted counter: paw raised
in a "shhh", eyes glancing sideways, steaming cookie tray, glowing brick
oven with stockings, snowy night window, string lights, a wreath, a
crescent-moon "closed" sign, and a tiny mouse customer peeking from behind
the flour sack. The PNG is encoded manually with `zlib`/`struct`.

## Run

```sh
python3 main.py
```

Writes `entry.png` next to the script (and in the current directory), plus
`/output/entry.png` when `/output` exists. Output is 1024×1024 and well
under 1 MiB.

## License

MIT — see `LICENSE`.


[![make.fun](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)
![rank](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/xtractea/cat-bakery-1226b/rank.svg)
![reward](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf/xtractea/cat-bakery-1226b/reward.svg)
