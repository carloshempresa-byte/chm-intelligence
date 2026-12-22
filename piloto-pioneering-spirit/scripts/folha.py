"""folha de contato: python3 folha.py <pasta> <saida> [altura]"""
import sys, glob
from PIL import Image
fs = sorted(glob.glob(sys.argv[1] + '/0*.png')); h = int(sys.argv[3]) if len(sys.argv) > 3 else 900
im = [Image.open(f).convert('RGB') for f in fs]; im = [i.resize((int(i.width * h / i.height), h)) for i in im]
s = Image.new('RGB', (sum(i.width for i in im), h)); x = 0
for i in im: s.paste(i, (x, 0)); x += i.width
s.save(sys.argv[2], quality=90)
