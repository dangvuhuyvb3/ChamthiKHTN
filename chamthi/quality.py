"""Phát hiện ô bị loá/mất nét: ô nào cũng in sẵn vòng tròn, không thấy vòng là ảnh hỏng chỗ đó."""
import cv2
import numpy as np

MIN_CONTRAST = 0.22  # vòng in phải tối hơn giấy xung quanh ít nhất 22%
ANGLES = np.linspace(0, 2 * np.pi, 24, endpoint=False)

def washed_out(img, template):
    """img: ảnh đã nắn thẳng. Trả về tên các ô có bong bóng không còn nhìn thấy."""
    gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    h, w = gray.shape
    bad = set()
    for block in template.blocks:
        for field, bubbles in block.iter_field_bubbles():
            for b in bubbles:
                r = b.radius
                # dò bán kính từng hướng để chịu được lệch vài điểm ảnh
                radii = np.arange(r - 3, r + 4)[:, None]
                xs = np.clip((b.cx + radii * np.cos(ANGLES)).round().astype(int), 0, w - 1)
                ys = np.clip((b.cy + radii * np.sin(ANGLES)).round().astype(int), 0, h - 1)
                ring = gray[ys, xs].min(axis=0)
                s = int(r * 1.6)
                x, y = int(b.cx), int(b.cy)
                paper = np.percentile(gray[max(y - s, 0):y + s, max(x - s, 0):x + s], 90)
                seen = np.mean(ring < paper * (1 - MIN_CONTRAST))
                if seen < 0.7:
                    bad.add(field)
    return sorted(bad)
