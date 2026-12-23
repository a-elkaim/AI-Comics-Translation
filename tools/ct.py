"""Uses the detection, OCR and cleaning code of comic-translate (https://github.com/ogkalu2/comic-translate) without its window.
Set the environment variable COMIC_TRANSLATE to the folder of its repository. Its machine translation is not used."""
import os, sys
REPO = os.environ.get('COMIC_TRANSLATE') or sys.exit('Set COMIC_TRANSLATE to the folder of the comic-translate repository')
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
sys.path.insert(0, os.path.abspath(REPO))
import onnxruntime as ort
_Session = ort.InferenceSession


class Limited(_Session):        # keep the computer usable while the models run
    def __init__(self, path, sess_options=None, **k):
        o = sess_options or ort.SessionOptions()
        o.intra_op_num_threads = int(os.environ.get('CT_THREADS', max(1, min(5, (os.cpu_count() or 4) // 2)))); o.inter_op_num_threads = 1
        _Session.__init__(self, path, sess_options=o, **k)


ort.InferenceSession = Limited
from PySide6.QtWidgets import QApplication
app = QApplication.instance() or QApplication([])
import cv2, numpy as np, imkit as imk
from modules.detection.processor import TextBlockDetector
from modules.ocr.processor import OCRProcessor
from modules.utils.textblock import sort_blk_list
from modules.utils.image_utils import PreparedBlockMasks, generate_mask
from modules.inpainting.schema import Config
from pipeline.inpainting import InpaintingHandler, call_inpaint_image


class UI:
    def tr(self, s): return s


class Settings:
    ui = UI()
    def get_tool_selection(self, k): return {'detector': 'RT-DETR-v2', 'ocr': 'Default', 'inpainter': 'LaMa', 'translator': 'Custom'}[k]
    def is_gpu_enabled(self): return False
    def get_credentials(self, k=None): return {}
    def get_llm_settings(self): return {}


class Main:
    settings_page = Settings(); lang_mapping = {}; webtoon_mode = False


M = Main(); det = TextBlockDetector(M.settings_page); inp = InpaintingHandler(M)


def load(path):
    return cv2.cvtColor(cv2.imdecode(np.fromfile(str(path), np.uint8), 1), cv2.COLOR_BGR2RGB)


def read(img, lang):
    """Text blocks of a page, in reading order, with their text."""
    b = det.detect(img)
    if not b:
        return []
    o = OCRProcessor(); o.initialize(M, lang); o.process(img, b)
    return sort_blk_list(b, False)


def clean(img, blocks):
    """Erase the lettering of these blocks and rebuild what is behind it."""
    p = PreparedBlockMasks(img); m = generate_mask(img, blocks, prepared_masks=p)
    return imk.convert_scale_abs(call_inpaint_image(inp, img, m, Config(hd_strategy='Crop', hd_strategy_crop_margin=512, hd_strategy_crop_trigger_size=512), blk_list=blocks, prepared_masks=p))


def dump(b):
    return dict(xyxy=[int(v) for v in b.xyxy], cls=b.text_class, text=b.text, angle=float(b.angle or 0))
