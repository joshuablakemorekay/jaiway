"""Crop the photos of the monks of Wat Mahathat into matching portraits.

    python scripts/build_monk_portraits.py

Josh's photos (2026-12-06) are all different shapes: some wide, some tall,
some with the monk off to one side. The monks page of the printed book
shows them side by side, so each is cropped here to the same 3:4
head-and-shoulders frame and saved in the book folder's "Monks" folder,
where build_chanting_print.py picks them up. The originals are never
changed.

Each box is (left, top, right, bottom) in pixels of the original photo,
after turning it the right way up. Change a box and run this again to
move a crop.
"""
import os

from PIL import Image, ImageOps

BOOK_FOLDER = os.path.join(os.path.expanduser('~'), 'OneDrive', 'Documents', 'Documents', 'SMOALD',
                           'Jaiway', 'Digital Chanting Book')
PHOTOS = os.path.join(BOOK_FOLDER, 'Photos')
OUT = os.path.join(BOOK_FOLDER, 'Monks')

# key: (original file in Photos, crop box)
PORTRAITS = {
    'laow':    ('68E77843-0923-436B-9897-9F1A1DF70679.jpg', (380, 80, 800, 640)),
    'robert':  ('IMG_1785.jpg', (530, 300, 890, 780)),
    'wichet':  ('IMG_1779.JPG', (440, 170, 1040, 970)),
    'apichat': ('IMG_1759.JPG', (495, 560, 1035, 1280)),
    'joshua':  ('IMG_1725.jpg', (395, 40, 763, 531)),
}

SIZE = (600, 800)   # 3:4; about 300 dpi at the printed size


def main():
    os.makedirs(OUT, exist_ok=True)
    for key, (name, box) in PORTRAITS.items():
        im = ImageOps.exif_transpose(Image.open(os.path.join(PHOTOS, name))).convert('RGB')
        im = im.crop(box).resize(SIZE, Image.LANCZOS)
        path = os.path.join(OUT, f'{key}.jpg')
        im.save(path, quality=92)
        print(f'{key}: {name} -> {path}')


if __name__ == '__main__':
    main()
