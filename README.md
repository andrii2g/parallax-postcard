# Parallax Postcard

Turn three equal-size PNG layers into a three-second looping GIF. The same camera motion shifts the foreground, midground, and background by different amounts, making the flat illustration read as a scene with depth.

## Run the lighthouse scene

![A lighthouse postcard looping as nearby grasses sweep past the distant cliffs](docs/lighthouse-preview.gif)

From the repository root, install Pillow and render the bundled layers in back-to-front order.

```powershell
python -m pip install -r requirements.txt
python parallax.py assets/background.png assets/midground.png assets/foreground.png --output postcard.gif
```

The command writes `postcard.gif`, a 640 × 400 GIF with 60 frames and a three-second loop. Open it in a desktop GIF viewer and watch the grasses sweep past the lighthouse while the distant cliffs barely move.

## Use your own layers

Pass three single-frame PNGs with the same pixel dimensions. Keep transparent areas in the middle and front layers so the artwork behind them shows through. The renderer composites onto a warm sky matte and uses a centered crop. For a 720 × 480 source, it leaves a 40-pixel border on each side and produces a 640 × 400 GIF. Extend the distant artwork into that border so it covers the viewport at every position. The crop and motion scale with the input dimensions.

The loop samples the camera path 60 times, at 50 ms per frame. The foreground uses the full offset, the midground uses half, and the background uses one sixth. In the lighthouse scene their horizontal offsets range from −36 to +36, −18 to +18, and −6 to +6 pixels respectively. At three seconds playback returns to the starting pose.

The lighthouse layers were created with built-in ImageGen using a shared mid-century gouache and screen-print travel-postcard style. The three prompts featured sunset over forested Pacific Northwest cliffs and a teal sea, a red-roofed lighthouse and keeper’s cottage on a rocky cape, and dark windswept dune grasses with ochre seed heads.

## Verify the renderer

```powershell
python -m unittest discover -v
```
