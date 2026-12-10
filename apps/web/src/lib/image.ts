export type PhotoMeta = { lat?: number; lng?: number; takenAt?: string }

/** Read GPS and capture time from the original photo, before anything strips them. */
export async function readPhotoMeta(file: File): Promise<PhotoMeta> {
  try {
    // Loaded on demand: only needed once someone attaches a photo.
    const { default: exifr } = await import('exifr')
    const data = (await exifr.parse(file, {
      gps: true,
      pick: ['DateTimeOriginal', 'latitude', 'longitude'],
    })) as { latitude?: number; longitude?: number; DateTimeOriginal?: Date } | undefined
    if (!data) return {}
    return {
      lat: typeof data.latitude === 'number' ? data.latitude : undefined,
      lng: typeof data.longitude === 'number' ? data.longitude : undefined,
      takenAt: data.DateTimeOriginal instanceof Date ? data.DateTimeOriginal.toISOString() : undefined,
    }
  } catch {
    return {}
  }
}

/**
 * Shrink and re-encode in the browser. Drawing to a canvas drops all EXIF (location,
 * device), and a ~1600 px JPEG keeps uploads small on slow networks.
 */
export async function compressImage(file: File, maxSide = 1600, quality = 0.8): Promise<Blob> {
  const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
  const scale = Math.min(1, maxSide / Math.max(bitmap.width, bitmap.height))
  const canvas = document.createElement('canvas')
  canvas.width = Math.round(bitmap.width * scale)
  canvas.height = Math.round(bitmap.height * scale)
  canvas.getContext('2d')!.drawImage(bitmap, 0, 0, canvas.width, canvas.height)
  bitmap.close()
  return new Promise((resolve, reject) =>
    canvas.toBlob(
      (b) => (b ? resolve(b) : reject(new Error('Could not process photo'))),
      'image/jpeg',
      quality,
    ),
  )
}
