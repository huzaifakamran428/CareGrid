"""Optional local text extraction. Never send documents out or infer a treatment."""
from io import BytesIO
import shutil
import subprocess

from PIL import Image


def scan_document(content, mime):
    if not shutil.which('tesseract'):
        return ''
    try:
        if mime == 'application/pdf':
            if not shutil.which('pdftoppm'):
                return ''
            content = subprocess.run(
                ['pdftoppm', '-f', '1', '-l', '1', '-singlefile', '-scale-to', '1800', '-png', '-'],
                input=content, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                check=True, timeout=5,
            ).stdout
        with Image.open(BytesIO(content), formats=('PNG', 'JPEG')) as image:
            if image.width * image.height > 16_000_000:
                return ''
            image.thumbnail((2000, 2000))
            raster = BytesIO()
            image.convert('L').save(raster, format='PNG')
        result = subprocess.run(
            ['tesseract', 'stdin', 'stdout', '--psm', '6'], input=raster.getvalue(),
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, check=True, timeout=8,
        )
        return result.stdout.decode('utf-8', 'replace').replace('\0', '').strip()[:2500]
    except (OSError, ValueError, Image.DecompressionBombError, subprocess.SubprocessError):
        return ''
