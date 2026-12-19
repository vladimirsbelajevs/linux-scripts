"""Adapt verified upstream sources in the private Pixal3D staging directory."""
from pathlib import Path
import shutil
import sys

dst = Path(sys.argv[1])
pix = dst / "pixal3d"
naf = dst / "src"


def change(file, old, new, count=1):
    text = file.read_text()
    if text.count(old) != count:
        raise ValueError(f"Unexpected upstream code at {file}: {old}")
    file.write_text(text.replace(old, new))


# Only the posed view reader and the stage configurations are needed from the demo.
entry = dst / "inference_mv.py"
code = entry.read_text()
entry.write_text("import json, math, os, numpy as np, torch\nfrom PIL import Image\n" +
                 code[code.index("IMAGE_COND_CONFIGS ="):code.index("def build_image_cond_model")] +
                 code[code.index("def load_rgba"):code.index("def run_inference")])
for name in ("__init__.py", "trainers/__init__.py", "trainers/flow_matching/__init__.py",
             "trainers/flow_matching/mixins/__init__.py"):
    (pix / name).write_text("")
(naf / "model/__init__.py").write_text("")
change(naf / "layers/__init__.py", "from .attentions import CrossAttention",
       "from mv_attention import CrossAttention")
sparse = pix / "modules/sparse"
change(sparse / "config.py", "env_sparse_conv_backend in ['none',", "env_sparse_conv_backend in ['pytorch', 'none',")
shutil.copyfile(Path(__file__).resolve().parents[1] / "trellis2/backends/pytorch.py",
                sparse / "conv/conv_pytorch.py")
change(pix / "pipelines/samplers/flow_euler.py",
       "            ret.pred_x_t.append(out.pred_x_prev)\n            ret.pred_x_0.append(out.pred_x_0)", "")
# Keep Tencent's run_mv, projection and flow stages. Stop at geometry latents.
pipeline = pix / "pipelines/pixal3d_image_to_3d.py"
code = pipeline.read_text().split("        # ---- Stage 4: Texture (proj) ----")[0]
if "del cond_shape_hr, noise_hr, hr_slat, hr_coords_unique" not in code or "tex_grid_res =" in code:
    raise ValueError("Unexpected Pixal3D cascade")
code = code[:code.index("        # Check pipeline type", code.index("    def run("))] + '''
        hr_resolution = 1024
''' + code[code.index("        # Extract camera params", code.index("    def run(")):]
pipeline.write_text("from __future__ import annotations\n" + code + "        return shape_slat, actual_hr_resolution\n")
change(pipeline, "from . import samplers, rembg", "from . import samplers")
change(pipeline, "from ..modules import image_feature_extractor\nfrom ..representations import Mesh, MeshWithVoxel", "")
change(pipeline, "        # ---- Stage 3a: Upsample LR → HR ----",
       """        if pipeline_type == '512':
            return lr_slat, 512
""")
proj = pix / "trainers/flow_matching/mixins/image_conditioned_proj.py"
# Inject the local encoder into the reference extractor instead of downloading it.
code = proj.read_text().split("class DinoV3VaeProjFeatureExtractor")[0]
proj.write_text(code)
change(proj, "self.model_name = model_name", "self.model_name = 'local'")
change(proj, "self.model = DINOv3ViTModel.from_pretrained(model_name)", "self.model = model_name")
code = proj.read_text()
proj.write_text(code[:code.index("    def _load_naf(")] + '''
    def _load_naf(self):
        if self.naf_model is None:
            raise RuntimeError("Missing local NAF encoder")

    def extract_features(self, image):
        features = [self.model.forward_features(x) for x in image.split(1)]
        return F.layer_norm(torch.cat(features), (self.embed_dim,))

''' + code[code.index("    def forward(", code.index("    def extract_features(")):])
