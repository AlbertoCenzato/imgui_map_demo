from typing import Callable

from imgui_bundle import hello_imgui, imgui


def create_default_docking_splits() -> list[hello_imgui.DockingSplit]:
    # Define the default docking splits,
    # i.e. the way the screen space is split in different target zones for the dockable windows
    # We want to split "MainDockSpace" (which is provided automatically) into three zones, like this:
    #
    #    ___________________________________________
    #    |        |                                |
    #    | Files  |                                |
    #    | Space  |    MainDockSpace               |
    #    |        |                                |
    #    |        |                                |
    #    |        |                                |
    #    -------------------------------------------

    # Uncomment the next line if you want to always start with this layout.
    # Otherwise, modifications to the layout applied by the user layout will be remembered.
    # runner_params.docking_params.layout_condition = hello_imgui.DockingLayoutCondition.ApplicationStart

    # Add a space to the left which occupies a column whose width is 25% of the app width
    files_split = hello_imgui.DockingSplit()
    files_split.initial_dock = "MainDockSpace"
    files_split.new_dock = "FilesSpace"
    files_split.direction = imgui.Dir_.left
    files_split.ratio = 0.20

    return [files_split]


def create_dockable_windows(
    app_state, gui_files, gui_main
) -> list[hello_imgui.DockableWindow]:
    # add a Window to FilesSpace
    log_files_window = hello_imgui.DockableWindow()
    log_files_window.label = "Files"
    log_files_window.dock_space_name = "FilesSpace"
    log_files_window.gui_function = lambda: gui_files(app_state)

    # add a window to GTSpaces
    gt_images_window = hello_imgui.DockableWindow()
    gt_images_window.label = "Main"
    gt_images_window.dock_space_name = "MainDockSpace"
    gt_images_window.gui_function = lambda: gui_main(app_state)

    dockable_windows = [
        log_files_window,
        gt_images_window,
    ]
    return dockable_windows


def create_default_layout(app_state, gui_files, gui_main) -> hello_imgui.DockingParams:
    docking_params = hello_imgui.DockingParams()
    docking_params.docking_splits = create_default_docking_splits()
    docking_params.dockable_windows = create_dockable_windows(
        app_state, gui_files, gui_main
    )
    return docking_params


def show_menu_gui(runner_params: hello_imgui.RunnerParams):
    hello_imgui.show_app_menu(runner_params)
    hello_imgui.show_view_menu(runner_params)


def make_runner_params(
    app_name: str, gui_top_toolbar: Callable
) -> hello_imgui.RunnerParams:
    # Hello ImGui params (they hold the settings as well as the Gui callbacks)
    runner_params = hello_imgui.RunnerParams()
    runner_params.app_window_params.window_title = app_name
    runner_params.imgui_window_params.menu_app_title = app_name
    runner_params.app_window_params.window_geometry.size = (1920, 1080)
    runner_params.app_window_params.restore_previous_geometry = True
    runner_params.app_window_params.borderless = False
    runner_params.app_window_params.borderless_movable = True
    runner_params.app_window_params.borderless_resizable = True
    runner_params.app_window_params.borderless_closable = True

    runner_params.fps_idling.enable_idling = True
    runner_params.fps_idling.fps_idle = 5

    ############
    # MENU BAR #
    ############
    # Here, we fully customize the menu bar:
    # by setting `show_menu_bar` to True, and `show_menu_app` and `show_menu_view` to False,
    # HelloImGui will display an empty menu bar, which we can fill with our own menu items via the callback `show_menus`
    runner_params.imgui_window_params.show_menu_bar = True
    runner_params.imgui_window_params.show_menu_app = False
    runner_params.imgui_window_params.show_menu_view = False
    runner_params.callbacks.show_menus = lambda: show_menu_gui(runner_params)

    ############
    # TOOLBARS #
    ############
    # toolbar options
    edge_toolbar_options = hello_imgui.EdgeToolbarOptions()
    edge_toolbar_options.size_em = 2.5
    # edge_toolbar_options.window_bg = ImVec4(0.8, 0.8, 0.8, 0.35)
    # top toolbar
    runner_params.callbacks.add_edge_toolbar(
        hello_imgui.EdgeToolbarType.top,
        gui_top_toolbar,
        edge_toolbar_options,
    )
    # right toolbar
    # edge_toolbar_options.window_bg.w = 0.4
    # runner_params.callbacks.add_edge_toolbar(
    #     hello_imgui.EdgeToolbarType.right,
    #     lambda: show_right_toolbar(app_state),
    #     edge_toolbar_options,
    # )

    #########
    # STYLE #
    #########
    # 1. Change theme
    tweaked_theme = runner_params.imgui_window_params.tweaked_theme
    tweaked_theme.theme = hello_imgui.ImGuiTheme_.microsoft_style
    tweaked_theme.tweaks.rounding = 10.0
    # 2. Customize ImGui style at startup
    # def setup_imgui_style():
    #     # Reduce spacing between items ((8, 4) by default)
    #     imgui.get_style().item_spacing = (6, 4)
    # runner_params.callbacks.setup_imgui_style = setup_imgui_style

    ##############
    # STATUS BAR #
    ##############
    runner_params.imgui_window_params.show_status_bar = False
    # Add custom widgets in the status bar
    # runner_params.callbacks.show_status = lambda: status_bar_gui(app_state)

    ##############
    # DOCK SPACE #
    ##############
    # First, tell HelloImGui that we want full screen dock space (this will create "MainDockSpace")
    runner_params.imgui_window_params.default_imgui_window_type = (
        hello_imgui.DefaultImGuiWindowType.provide_full_screen_dock_space
    )
    # In this demo, we also demonstrate multiple viewports: you can drag windows outside
    # out the main window in order to put their content into new native windows
    runner_params.imgui_window_params.enable_viewports = True
    return runner_params
