import json
import os

import numpy as np
from PIL import Image
from PIL.PngImagePlugin import PngInfo

import folder_paths


class SaveImageWithSourceExif:
    """
    Save an IMAGE while copying EXIF metadata (date/time, camera, GPS, etc.)
    from a source image in ComfyUI's input/ directory. Useful when you want
    the upscaled/edited version of a vacation photo to retain the original's
    camera metadata.
    """

    def __init__(self):
        self.output_dir = folder_paths.get_output_directory()
        self.type = "output"

    @classmethod
    def INPUT_TYPES(cls):
        input_dir = folder_paths.get_input_directory()
        files = sorted(
            f for f in os.listdir(input_dir)
            if os.path.isfile(os.path.join(input_dir, f))
        )
        try:
            files = folder_paths.filter_files_content_types(files, ["image"])
        except Exception:
            pass

        return {
            "required": {
                "images": ("IMAGE",),
                "source_image": (files, {"image_upload": True,
                                          "tooltip": "Original file in input/ whose EXIF should be copied. Use the upload button to add a new file."}),
                "filename_prefix": ("STRING", {"default": "ComfyUI"}),
                "format": (["jpg", "png"],),
                "quality": ("INT", {"default": 95, "min": 1, "max": 100, "step": 1}),
            },
            "hidden": {"prompt": "PROMPT", "extra_pnginfo": "EXTRA_PNGINFO"},
        }

    RETURN_TYPES = ()
    FUNCTION = "save"
    OUTPUT_NODE = True
    CATEGORY = "image"

    @staticmethod
    def _read_source_exif(source_image):
        if not source_image:
            return None
        try:
            src_path = folder_paths.get_annotated_filepath(source_image)
            if not src_path or not os.path.exists(src_path):
                print(f"[SaveImageWithSourceExif] source not found: {source_image}")
                return None
            with Image.open(src_path) as src:
                # Prefer raw EXIF bytes from info (preserves MakerNote etc.)
                raw = src.info.get("exif")
                if raw:
                    return raw
                exif_obj = src.getexif()
                if exif_obj and len(exif_obj):
                    return exif_obj.tobytes()
        except Exception as e:
            print(f"[SaveImageWithSourceExif] EXIF read failed for {source_image}: {e}")
        return None

    def save(self, images, source_image, filename_prefix, format, quality,
             prompt=None, extra_pnginfo=None):
        src_exif = self._read_source_exif(source_image)
        copied = "copied EXIF" if src_exif else "no EXIF available"

        full_output_folder, filename, counter, subfolder, _ = folder_paths.get_save_image_path(
            filename_prefix, self.output_dir, images.shape[2], images.shape[1]
        )

        results = []
        for img_tensor in images:
            arr = (img_tensor.cpu().numpy() * 255.0).clip(0, 255).astype(np.uint8)
            pil_img = Image.fromarray(arr)

            fname = f"{filename}_{counter:05}_.{format}"
            fpath = os.path.join(full_output_folder, fname)

            if format == "jpg":
                save_kwargs = {"quality": int(quality), "subsampling": 0}
                if src_exif:
                    save_kwargs["exif"] = src_exif
                pil_img.save(fpath, "JPEG", **save_kwargs)
            else:
                pnginfo = PngInfo()
                if prompt is not None:
                    pnginfo.add_text("prompt", json.dumps(prompt))
                if extra_pnginfo is not None:
                    for k, v in extra_pnginfo.items():
                        pnginfo.add_text(k, json.dumps(v))
                save_kwargs = {"pnginfo": pnginfo}
                if src_exif:
                    save_kwargs["exif"] = src_exif
                pil_img.save(fpath, "PNG", **save_kwargs)

            print(f"[SaveImageWithSourceExif] wrote {fpath} ({copied})")
            counter += 1
            results.append({"filename": fname, "subfolder": subfolder, "type": self.type})

        return {"ui": {"images": results}}


NODE_CLASS_MAPPINGS = {"SaveImageWithSourceExif": SaveImageWithSourceExif}
NODE_DISPLAY_NAME_MAPPINGS = {"SaveImageWithSourceExif": "Save Image (copy EXIF from source)"}
