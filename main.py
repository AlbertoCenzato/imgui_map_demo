import dataclasses
from pathlib import Path

import cv2
from imgui_bundle import imgui, imgui_ctx, immapp

import image_opengl
import imgui_utils


@dataclasses.dataclass
class Map:
    name: str
    path: Path
    img: image_opengl.ImageData
    img_params: image_opengl.ImageDrawParams


class AppState:
    def __init__(
        self,
        map: Map | None,
        boat: image_opengl.ImageData | None,
        boat_params: image_opengl.OverlayDrawParams | None,
    ):
        self.map = map
        self.boat = boat
        self.boat_params = boat_params
        self.boat_position = imgui.ImVec2(0.0, 0.0)
        self.boat_speed = 10.0
        self.selected_file = "Rotterdam"


def main():
    app_state = AppState(None, None, None)

    runner_params = imgui_utils.make_runner_params(
        "Boat Tracking", lambda: gui_top_toolbar(app_state)
    )

    # Set default layout
    runner_params.docking_params = imgui_utils.create_default_layout(
        app_state, gui_files, gui_main
    )

    ###########
    # RUN APP #
    ###########
    immapp.run(runner_params)


def gui_top_toolbar(app: AppState):
    imgui.text("Top Toolbar")


def gui_files(app: AppState):
    with imgui_ctx.begin_list_box("Files"):
        changed, selected = imgui.selectable(
            "Rotterdam", app.selected_file == "Rotterdam"
        )
        if selected:
            app.selected_file = "Rotterdam"

        changed, selected = imgui.selectable(
            "Amsterdam", app.selected_file == "Amsterdam"
        )
        if selected:
            app.selected_file = "Amsterdam"


def load_map(map_name: str) -> Map:
    map_filename = f"{map_name}.png"
    map_path = Path(__file__).parent / "assets" / map_filename
    img, params = load_image(map_path)
    return Map(map_name, map_path, img, params)


def gui_main(app: AppState):
    imgui.text("Main")
    if app.map is None or app.map.name != app.selected_file:
        # Load images the first time this function is called or when the selected file changes.
        # NOTE: images must be created while inside a valid OpenGL context. This means that
        # the images must be loaded inside the immapp.run() main loop.
        app.map = load_map(app.selected_file)
        boat_img, boat_params = load_image(
            Path(__file__).parent / "assets" / "boat.png"
        )
        app.boat = boat_img

        boat_params.scale = imgui.ImVec2(0.2, 0.2)
        app.boat_params = image_opengl.OverlayDrawParams(
            boat_params, True, True, True, True
        )
    else:
        # Update the boat position based on user input.
        if imgui.is_key_pressed(imgui.Key.left_arrow):
            app.boat_position.x -= app.boat_speed
        if imgui.is_key_pressed(imgui.Key.right_arrow):
            app.boat_position.x += app.boat_speed
        if imgui.is_key_pressed(imgui.Key.up_arrow):
            app.boat_position.y -= app.boat_speed
        if imgui.is_key_pressed(imgui.Key.down_arrow):
            app.boat_position.y += app.boat_speed

        app.boat_params.params.translate = app.boat_position

        # Draw the map with the boat(s) overlay
        image_opengl.draw_image(
            "Image", app.map.img, app.map.img_params, [(app.boat, app.boat_params)]
        )


def load_image(
    image_path: Path,
) -> tuple[image_opengl.ImageData, image_opengl.ImageDrawParams]:
    img = cv2.imread(str(image_path), cv2.IMREAD_UNCHANGED)  # load image as numpy array
    if img is None:
        raise ValueError(f"Failed to load image from {image_path}")
    print(f"Loaded image from {image_path}: {img.shape}")
    color_transform = cv2.COLOR_BGR2RGBA if img.shape[2] == 4 else cv2.COLOR_BGR2RGB
    img = cv2.cvtColor(img, color_transform)  # convert to RGB

    canvas_size = imgui.ImVec2(img.shape[1], img.shape[0])  # display area size in pixel
    scale = imgui.ImVec2(1.0, 1.0)  # image scaling
    translate = imgui.ImVec2(0.0, 0.0)  # image translation inside display canvas

    # locked=False means the user can interact (drag, zoom) with the image
    draw_params = image_opengl.ImageDrawParams(
        canvas_size, scale, translate, locked=True
    )

    img_opengl = image_opengl.ImageData.from_numpy(img)  # upload image to gpu
    return img_opengl, draw_params


if __name__ == "__main__":
    main()
