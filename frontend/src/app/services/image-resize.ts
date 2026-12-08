/**
 * Verkleinert ein Foto im Browser, bevor es hochgeladen wird.
 *
 * Handyfotos sind oft 3–8 MB groß und 4000 px breit. Der Server speichert
 * ohnehin höchstens 1920 px, also schicken wir gleich eine kleinere Version:
 * Der Upload ist schneller und bleibt sicher unter Größenlimits.
 * Klappt das Verkleinern nicht (alter Browser, exotisches Format), wird das
 * Originalbild verwendet.
 */
export const MAX_UPLOAD_DIMENSION = 1920;

export async function resizeImageForUpload(
  file: File,
  maxDimension = MAX_UPLOAD_DIMENSION,
  quality = 0.88,
): Promise<File> {
  if (typeof createImageBitmap !== 'function' || typeof document === 'undefined') {
    return file;
  }

  let bitmap: ImageBitmap | null = null;
  try {
    // "from-image" dreht Handyfotos anhand der EXIF-Angabe richtig herum.
    bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' });
    const scale = Math.min(1, maxDimension / Math.max(bitmap.width, bitmap.height));
    if (scale === 1 && file.size <= 1.5 * 1024 * 1024) {
      return file;
    }

    const width = Math.max(1, Math.round(bitmap.width * scale));
    const height = Math.max(1, Math.round(bitmap.height * scale));
    const canvas = document.createElement('canvas');
    canvas.width = width;
    canvas.height = height;
    const context = canvas.getContext('2d');
    if (!context) return file;
    context.drawImage(bitmap, 0, 0, width, height);

    const outputType = file.type === 'image/png' ? 'image/png' : 'image/jpeg';
    const blob = await new Promise<Blob | null>(resolve =>
      canvas.toBlob(resolve, outputType, outputType === 'image/jpeg' ? quality : undefined),
    );
    if (!blob || blob.size >= file.size) return file;

    const extension = outputType === 'image/png' ? 'png' : 'jpg';
    const baseName = file.name.replace(/\.[^.]+$/, '') || 'rezeptbild';
    return new File([blob], `${baseName}.${extension}`, { type: outputType });
  } catch {
    return file;
  } finally {
    bitmap?.close();
  }
}
