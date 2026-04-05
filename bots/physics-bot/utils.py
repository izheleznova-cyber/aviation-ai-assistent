from PIL import Image, ExifTags
import io
import logging

logger = logging.getLogger(__name__)

def compress_image(image_bytes: bytes, max_size: tuple = (1024, 1024)) -> bytes:
    """Сжимает изображение и исправляет ориентацию (EXIF)."""
    try:
        image = Image.open(io.BytesIO(image_bytes))
        
        # Исправляем ориентацию по EXIF
        try:
            for orientation in ExifTags.TAGS.keys():
                if ExifTags.TAGS[orientation] == 'Orientation':
                    break
            exif = image._getexif()
            if exif is not None:
                orientation_value = exif.get(orientation)
                if orientation_value == 3:
                    image = image.rotate(180, expand=True)
                elif orientation_value == 6:
                    image = image.rotate(270, expand=True)
                elif orientation_value == 8:
                    image = image.rotate(90, expand=True)
        except:
            pass
        
        # Конвертируем в RGB
        if image.mode in ('RGBA', 'P'):
            image = image.convert('RGB')
        
        # Сжимаем
        image.thumbnail(max_size, Image.Resampling.LANCZOS)
        
        output = io.BytesIO()
        image.save(output, format='JPEG', quality=75, optimize=True)
        
        logger.info(f"📦 Обработка фото: {len(image_bytes)} → {len(output.getvalue())} байт")
        return output.getvalue()
        
    except Exception as e:
        logger.error(f"❌ Ошибка сжатия: {e}")
        return image_bytes
