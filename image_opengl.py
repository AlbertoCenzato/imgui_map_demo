import dataclasses
import enum
import logging
from typing import Callable, Optional

import numpy as np
import OpenGL.GL as gl
from imgui_bundle import imgui


def _is_opengl_context_active():
    try:
        version = gl.glGetString(gl.GL_VERSION)
        return version is not None
    except gl.GLError:
        return False  # No valid context


class _ColorFormat(enum.Enum):
    GRAYSCALE = enum.auto()
    RGB = enum.auto()
    RGBA = enum.auto()


def _to_opengl_format(color_format: _ColorFormat) -> int:
    match color_format:
        case _ColorFormat.GRAYSCALE:
            return gl.GL_RED
        case _ColorFormat.RGB:
            return gl.GL_RGB
        case _ColorFormat.RGBA:
            return gl.GL_RGBA
        case _:
            raise ValueError("Unsupported color format")


class ImageData:
    @staticmethod
    def from_numpy(array: np.ndarray) -> "ImageData":
        """
        Create an ImageData object from a numpy array.
        The array can be either grayscale or RGB.
        Expected shapes are:
        - grayscale: (H, W) or (H, W, 1)
        - rgb: (H, W, 3)
        - rgb with alpha: (H, W, 4)
        """
        if not _is_opengl_context_active():
            raise RuntimeError(
                "OpenGL context not active. Make sure you are creating the ImageData object within an active OpenGL context."
            )

        # Determine the color format
        if array.ndim == 3 and array.shape[2] == 1:
            # remove the last dimension
            array = array[:, :, 0]

        channels = array.shape[2] if array.ndim == 3 else 1
        if array.ndim == 2:  # grayscale
            # NOTE(alberto): Apparently, OpenGL does not support single channel textures, so we need to repeat the channel 3 times to make it RGB
            array = np.repeat(array[..., np.newaxis], 3, axis=2)
            color_format = _ColorFormat.GRAYSCALE
        elif array.ndim == 3:
            if array.shape[2] == 3:  # RGB
                color_format = _ColorFormat.RGB
            elif array.shape[2] == 4:  # RGBA
                color_format = _ColorFormat.RGBA
            else:
                raise ValueError(
                    f"Unsupported number of channels for image with shape {array.shape}"
                )
        else:
            raise ValueError(
                f"Unsupported image format for image with shape {array.shape}"
            )

        img_height, img_width = array.shape[:2]
        # NOTE(alberto): OpenGL requires the image width to be multiple of 4 so we need to pad the image if necessary
        if img_width % 4 != 0:
            pad_width = 4 - img_width % 4
            array = np.pad(array, ((0, 0), (0, pad_width), (0, 0)), mode="constant")
            img_height, img_width = array.shape[:2]
        img_data = array.tobytes()

        texture_id = gl.glGenTextures(1)
        logging.debug(
            f"Creating OpenGL texture {texture_id} with shape {array.shape}, detected format: {color_format.name}"
        )

        gl.glBindTexture(gl.GL_TEXTURE_2D, texture_id)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MIN_FILTER, gl.GL_LINEAR)
        gl.glTexParameteri(gl.GL_TEXTURE_2D, gl.GL_TEXTURE_MAG_FILTER, gl.GL_LINEAR)
        gl.glTexImage2D(
            gl.GL_TEXTURE_2D,
            0,
            gl.GL_RGBA,
            img_width,
            img_height,
            0,
            _to_opengl_format(color_format),
            gl.GL_UNSIGNED_BYTE,
            img_data,
        )
        gl.glBindTexture(gl.GL_TEXTURE_2D, 0)

        logging.debug(f"Created OpenGL texture {texture_id}")

        return ImageData(texture_id, img_width, img_height, channels)

    def __init__(self, texture_id: int | None, width: int, height: int, channels: int):
        if texture_id is None:
            self.texture_ref = None
        else:
            self.texture_ref = imgui.ImTextureRef(texture_id)
        self.width = width
        self.height = height
        self.channels = channels

    def delete(self):
        """Explicitly delete the OpenGL texture."""
        if self.texture_ref is None:
            return
        # NOTE(alberto): Make sure the opengl context is still active. If not it means the context has already been destroyed and the texture is already deleted. This typically happens at program shutdown.
        if _is_opengl_context_active():
            texture_id = self.texture_ref.get_tex_id()
            gl.glDeleteTextures(1, [texture_id])
            logging.debug(f"Deleted OpenGL texture {texture_id}")
        self.texture_ref = None  # Prevent accidental reuse

    def __enter__(self):
        """Enter the context (resource is already created)."""
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        """Ensure cleanup when exiting the context."""
        self.delete()

    def __del__(self):
        """Ensure cleanup in case the object is not explicitly deleted."""
        self.delete()


def make_imvec2(x: float, y: float) -> imgui.ImVec2:
    return imgui.ImVec2(x, y)


@dataclasses.dataclass
class ImageDrawParams:
    canvas_size: imgui.ImVec2
    scale: imgui.ImVec2
    translate: imgui.ImVec2
    zoom_rate: float = 0.1
    zoom_min: float = 0.01
    scroll_rate: float = 20.0
    locked: bool = False


@dataclasses.dataclass
class OverlayDrawParams:
    params: ImageDrawParams
    scale_x: bool
    scale_y: bool
    translate_x: bool
    translate_y: bool

    @staticmethod
    def from_image_params(image_draw_params: ImageDrawParams) -> "OverlayDrawParams":
        params = dataclasses.replace(image_draw_params)
        return OverlayDrawParams(params, True, True, True, True)

    def sync(self, img_params: ImageDrawParams):
        if self.scale_x:
            self.params.scale.x = img_params.scale.x
        if self.scale_y:
            self.params.scale.y = img_params.scale.y
        if self.translate_x:
            self.params.translate.x = img_params.translate.x
        if self.translate_y:
            self.params.translate.y = img_params.translate.y


@dataclasses.dataclass
class DrawRect:
    p0: imgui.ImVec2
    p1: imgui.ImVec2


OverlayDrawCallback = Callable[
    [DrawRect, DrawRect, ImageDrawParams, ImageData, OverlayDrawParams],
    DrawRect,
]


def _default_overlay_draw_callback(
    canvas: DrawRect,
    img_rect: DrawRect,
    params: ImageDrawParams,
    overlay_img: ImageData,
    overlay_params: OverlayDrawParams,
) -> DrawRect:
    p = overlay_params.params
    overlay_rect_p0 = canvas.p0 + p.translate
    overlay_rect_p1 = overlay_rect_p0 + p.scale * p.canvas_size
    return DrawRect(overlay_rect_p0, overlay_rect_p1)


def draw_image(
    label: str,
    image: ImageData,
    params: ImageDrawParams,
    overlay: Optional[list[tuple[ImageData, OverlayDrawParams]]] = None,
    overlay_draw_callback: OverlayDrawCallback | None = None,
) -> bool:
    """Draw an image."""
    if overlay is None:
        overlay = []
    if overlay_draw_callback is None:
        overlay_draw_callback = _default_overlay_draw_callback

    draw_list = imgui.get_window_draw_list()

    imgui.begin_group()
    p0 = imgui.get_cursor_screen_pos()
    canvas = DrawRect(p0, p0 + params.canvas_size)

    imgui.invisible_button(
        label,
        params.canvas_size,
        imgui.ButtonFlags_.mouse_button_left
        | imgui.ButtonFlags_.mouse_button_right
        | imgui.ButtonFlags_.mouse_button_middle,
    )

    # --- handle user inputs ---
    params_changed = False
    if not params.locked:
        params_changed = _handle_user_interaction(params, canvas.p0)
        # NOTE(alberto): Sync overlay params with image params
        if params_changed:
            for overlay_img, overlay_params in overlay:
                overlay_params.sync(params)

    # Get current origin for the image
    img_p0 = canvas.p0 + params.translate

    img_size = imgui.ImVec2(image.width, image.height)
    img_rect = DrawRect(img_p0, img_p0 + params.scale * img_size)

    # Draw background and border
    draw_list.add_rect_filled(canvas.p0, canvas.p1, imgui.IM_COL32(50, 50, 50, 255))
    draw_list.add_rect(canvas.p0, canvas.p1, imgui.IM_COL32(255, 255, 255, 255))

    # Draw the image with OpenGL transformations
    offset = imgui.ImVec2(2.0, 2.0)
    draw_list.push_clip_rect(canvas.p0 + offset, canvas.p1 - offset, True)

    gl.glEnable(gl.GL_BLEND)
    gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)

    draw_list.add_image(image.texture_ref, img_rect.p0, img_rect.p1)

    for overlay_img, overlay_params in overlay:
        if overlay_img.channels != 4:
            raise ValueError("Overlay image must have 4 channels (RGBA)")

        # NOTE(alberto): implement custom logic for drawing the overlay image
        # ----------------------------------------------------------------------
        overlay_rect = overlay_draw_callback(
            canvas, img_rect, params, overlay_img, overlay_params
        )
        # ----------------------------------------------------------------------
        draw_list.add_image(overlay_img.texture_ref, overlay_rect.p0, overlay_rect.p1)

    gl.glDisable(gl.GL_BLEND)

    draw_list.pop_clip_rect()

    imgui.end_group()
    return params_changed


def fit_in_view(image: ImageData, params: ImageDrawParams):
    """Fit the image in the view."""
    x_ratio = image.width / params.canvas_size.x
    y_ratio = image.height / params.canvas_size.y
    ratio = max(x_ratio, y_ratio)
    params.scale = imgui.ImVec2(1.0 / ratio, 1.0 / ratio)
    params.translate = imgui.ImVec2(0.0, 0.0)


def compute_visible_roi(
    params: ImageDrawParams,
) -> tuple[imgui.ImVec2, imgui.ImVec2]:
    """Compute the visible region of interest (ROI) in the image."""
    roi_origin = -params.translate / params.scale
    roi_size = params.canvas_size / params.scale
    return roi_origin, roi_size


def _handle_user_interaction(params: ImageDrawParams, canvas_origin: imgui.ImVec2):
    io = imgui.get_io()
    canvas_hovered = imgui.is_item_hovered()
    canvas_active = imgui.is_item_active()

    updated_translation = params.translate
    updated_scale = params.scale

    # Zoom Handling if ctrl is pressed
    old_scale = imgui.ImVec2(params.scale.x, params.scale.y)
    if io.key_ctrl:
        zoom_mouse = io.mouse_wheel * params.zoom_rate
        zoom_delta = zoom_mouse * updated_scale.x

        # Calculate the mouse position relative to the image
        mouse_pos = imgui.get_mouse_pos()
        mouse_rel_to_image = (
            mouse_pos - canvas_origin - updated_translation
        ) / updated_scale

        # Update the scale
        updated_scale = updated_scale + imgui.ImVec2(zoom_delta, zoom_delta)
        updated_scale = imgui.ImVec2(
            max(params.zoom_min, min(100.0, updated_scale.x)),
            max(params.zoom_min, min(100.0, updated_scale.y)),
        )

        # Adjust the translation to keep the image under the mouse
        updated_translation = updated_translation - (
            mouse_rel_to_image * (updated_scale - old_scale)
        )

    # Panning Handling
    if canvas_active and imgui.is_mouse_dragging(imgui.MouseButton_.left, 1.0):
        updated_translation = updated_translation + io.mouse_delta
    elif canvas_hovered and io.mouse_wheel != 0.0 and not io.key_ctrl:
        offset = io.mouse_wheel * params.scroll_rate
        if io.key_shift:
            updated_translation.x += offset
        else:
            updated_translation.y += offset

    updated = (updated_translation != params.translate) or (
        updated_scale != params.scale
    )
    params.translate = updated_translation
    params.scale = updated_scale
    return updated


def autocompute_canvas_size(img_width: int, img_height: int) -> imgui.ImVec2:
    avail = imgui.get_content_region_avail()
    avail = imgui.ImVec2(0.95 * avail.x, 0.95 * avail.y)
    ratio = img_width / img_height
    return (
        imgui.ImVec2(avail.x, int(avail.x / ratio))
        if avail.x < avail.y
        else imgui.ImVec2(int(avail.y * ratio), avail.y)
    )
