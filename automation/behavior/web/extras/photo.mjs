import { write, check } from './support.mjs';
import { deflateSync, crc32 } from 'node:zlib';
// A deterministic, local RGB test card. No downloaded photos or network image service.
export function photo(file) {
  const w = 1200,
    h = 600;
  const word = (n) => {
    const bytes = Buffer.alloc(4);
    bytes.writeUInt32BE(n);
    return bytes;
  };
  const chunk = (name, data) => {
    const payload = Buffer.concat([Buffer.from(name), data]);
    return Buffer.concat([word(data.length), payload, word(crc32(payload))]);
  };
  const pixels = Buffer.alloc((3 * w + 1) * h);
  for (let y = 0; y < h; y++)
    for (let x = 0; x < w; x++) {
      const i = (3 * w + 1) * y + 1 + 3 * x;
      pixels[i] = (x + y) % 256;
      pixels[i + 1] = Math.floor((255 * y) / h);
      pixels[i + 2] = (x * 17 + y * 13) % 256;
    }
  write(
    file,
    Buffer.concat([
      Buffer.from('89504e470d0a1a0a', 'hex'),
      chunk('IHDR', Buffer.concat([word(w), word(h), Buffer.from([8, 2, 0, 0, 0])])),
      chunk('IDAT', deflateSync(pixels)),
      chunk('IEND', Buffer.alloc(0)),
    ]),
  );
}
export async function variants(page, provider, { processed = false } = {}) {
  const detail = await page.evaluate(async () => {
    const img = document.querySelector('img[alt="Orchard"]');
    if (!img) return { error: 'missing image' };
    await img.decode();
    const list = [img, ...document.querySelectorAll('picture source')]
      .map((el) =>
        el.srcset
          .split(',')
          .map((part) => {
            const [href, size] = part.trim().split(/\s+/);
            return { href, size };
          })
          .filter((x) => x.size && x.href && !x.href.startsWith('data:')),
      )
      .sort((a, b) => b.length - a.length);
    if ((list[0]?.length || 0) < 2) return { error: img.outerHTML.slice(0, 450) };
    const decoded = [];
    for (const { href, size } of [list[0][0], list[0].at(-1)]) {
      const url = new URL(href, location.href);
      if (url.origin !== location.origin) throw Error('Non-local image');
      const response = await fetch(url);
      if (!response.ok) throw Error('Asset ' + response.status + ' ' + url);
      const bitmap = await createImageBitmap(await response.blob());
      decoded.push({ size, w: bitmap.width, h: bitmap.height });
      bitmap.close();
    }
    return { decoded, visible: img.complete && img.naturalWidth > 0 };
  });
  const sizes = detail.decoded || [];
  const good =
    !!detail.visible &&
    new Set(sizes.map((x) => x.w)).size === 2 &&
    sizes.every((x) => x.w === x.h * 2 && (!x.size.endsWith('w') || parseInt(x.size) === x.w));
  if (!good) console.error('Responsive image diagnostic', detail);
  check(
    'wt',
    'Image component',
    'Render a local 1200 × 600 image with ' + provider + ' and decode two distinct advertised sizes.',
    true,
    good,
  );
  if (processed)
    check(
      't',
      'Image processing',
      'Decode two generated variants and verify a smaller image retains the original 2:1 proportions.',
      true,
      good && sizes.some((x) => x.w < 1200),
    );
}
