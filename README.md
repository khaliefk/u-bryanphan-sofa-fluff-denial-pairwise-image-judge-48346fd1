# Sofa Fluff Denial

[![make.fun · u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![rank](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/khaliefk/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/rank.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)
[![reward](https://make.fun/badge/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/khaliefk/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1/reward.svg)](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1?utm_source=github&utm_medium=readme&utm_campaign=u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1)

Entry for the make.fun bounty [Sofa Fluff Denial: Pairwise Image Judge](https://make.fun/bounty/u-bryanphan-sofa-fluff-denial-pairwise-image-judge-48346fd1).

A golden retriever sits bolt upright in the wreckage of a sofa cushion, fluff on its head, its nose and both paws, one ear flipped inside out. The speech bubble carries the whole defense: "WHAT CUSHION?"

## How it works

`main.py` uses only the Python standard library. It draws the scene with analytic shapes (ellipses, bezier blobs, thick capsules, scanline polygons) on a 2048x2048 supersampled buffer, box-downsamples to 1024x1024 for clean edges, and writes the PNG with a small hand-rolled encoder built on `zlib` and `struct`. No image assets, no fonts: the lettering in the speech bubble is a stroke glyph set defined in the code.

## Run

```sh
python3 main.py
```

Writes `/output/entry.png` when `/output` exists, otherwise `output/entry.png`. The result is a 1024x1024 PNG, about 93 KB.

## License

MIT. See [LICENSE](LICENSE).
