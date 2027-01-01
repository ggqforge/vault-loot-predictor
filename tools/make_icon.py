from PIL import Image, ImageDraw

S = 512
img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
d = ImageDraw.Draw(img)
# vertical background gradient inside a rounded square
for y in range(S):
    t = y / (S - 1)
    d.line([(0, y), (S, y)], fill=(int(26 + 20 * t), int(38 + 30 * t), int(62 + 42 * t), 255))
mask = Image.new("L", (S, S), 0)
ImageDraw.Draw(mask).rounded_rectangle([20, 20, S - 20, S - 20], radius=96, fill=255)
img.putalpha(mask)
d = ImageDraw.Draw(img)
# soft ground shadow
d.ellipse([84, 386, 430, 452], fill=(0, 0, 0, 95))
# chest body
d.rounded_rectangle([96, 236, 416, 390], radius=26, fill=(170, 112, 46, 255),
                    outline=(255, 205, 95, 255), width=13)
# chest lid
d.rounded_rectangle([96, 162, 416, 280], radius=26, fill=(212, 151, 62, 255),
                    outline=(255, 205, 95, 255), width=13)
# lid seam / band
d.rectangle([204, 162, 308, 390], fill=(230, 170, 68, 255))
d.rectangle([204, 162, 308, 390], outline=(255, 210, 100, 255), width=8)
# lock plate
d.rounded_rectangle([211, 252, 301, 340], radius=20, fill=(34, 44, 66, 255),
                    outline=(255, 218, 120, 255), width=9)
d.ellipse([241, 272, 271, 302], fill=(255, 218, 120, 255))
d.rectangle([250, 296, 262, 324], fill=(255, 218, 120, 255))
# top gem
d.polygon([(256, 68), (300, 112), (256, 156), (212, 112)], fill=(76, 220, 214, 255),
          outline=(180, 255, 250, 255))
d.line([(212, 112), (300, 112)], fill=(20, 80, 86, 255), width=6)
d.line([(256, 68), (256, 156)], fill=(20, 80, 86, 255), width=6)

img.save(r"C:\Users\ggq\Downloads\vault-loot-predictor\assets\vaultloot.ico",
         sizes=[(16, 16), (24, 24), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)])
img.save(r"C:\Users\ggq\Downloads\vault-loot-predictor\assets\vaultloot.png")
print("icon written")
