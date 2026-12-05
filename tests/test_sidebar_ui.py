import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "win32", "WPF requires Windows")
class SidebarTests(unittest.TestCase):
    def run_in_hub(self, check, style):
        from native.ui import ApartmentState, HubWindow, Page, Thread, ThreadStart
        from tools import paths, preferences

        errors = []

        def run():
            try:
                with tempfile.TemporaryDirectory() as profile, patch.object(paths, "DATA_DIR", Path(profile)), \
                        patch.object(Page, "run"), patch("native.ui.acrylic", side_effect=lambda _window, enabled, _dark: enabled):
                    preferences.update({"hub-style": style, "hub-theme": "dark", "hub-motion": "off"})
                    hub = HubWindow(1, "test", "")
                    try:
                        check(hub)
                    finally:
                        hub.window.Close()
            except BaseException as error:
                errors.append(error)

        thread = Thread(ThreadStart(run))
        thread.SetApartmentState(ApartmentState.STA)
        thread.Start()
        thread.Join()
        if errors:
            raise errors[0]

    def test_sidebar_actions_collapse_and_restore_sections(self):
        def check(hub):
            from System.Windows import RoutedEventArgs, Visibility
            from System.Windows.Automation import AutomationProperties
            from System.Windows.Controls import Button, MenuItem, TabControl
            from tools import preferences

            def click(button, routed_event=Button.ClickEvent):
                button.RaiseEvent(RoutedEventArgs(routed_event))

            def menu(tool, index):
                item = hub.navigation[tool].Parent.ContextMenu.Items[index]
                click(item, MenuItem.ClickEvent)

            nav = hub.widget("Nav")
            group = next(item for item in nav.Children if AutomationProperties.GetName(item) == "Tools")
            content = hub.navigation["automation"].Parent.Parent
            click(group)
            self.assertEqual(content.Visibility, Visibility.Collapsed)
            self.assertEqual(preferences.navigation(preferences.read())["collapsed"], ["tools"])

            menu("notes", 0)
            self.assertEqual(preferences.navigation(preferences.read())["pinned"], ["notes"])
            self.assertEqual(hub.navigation["notes"].Parent.Parent, nav)
            pin = hub.navigation["notes"].Parent.Children[1]
            self.assertEqual(pin.Visibility, Visibility.Visible)
            self.assertEqual(pin.Content.Fill, pin.Content.Stroke)
            click(pin)
            self.assertEqual(preferences.navigation(preferences.read())["pinned"], [])

            hub.go("settings")
            tabs = next(item for item in hub.current.panel.Children if isinstance(item, TabControl))
            self.assertEqual(tabs.Visibility, Visibility.Collapsed)
            menu("notes", 1)
            menu("clipboard", 2)
            self.assertEqual(tabs.Visibility, Visibility.Visible)
            self.assertNotIn("notes", hub.navigation)
            self.assertNotIn("clipboard", hub.navigation)
            self.assertEqual(hub.navigation["automation"].Parent.Parent.Visibility, Visibility.Collapsed)
            self.assertEqual([item.Header for item in tabs.Items], ["Hidden", "Removed"])
            for item in tabs.Items:
                click(item.Content.Children[0])
            self.assertEqual(tabs.Visibility, Visibility.Collapsed)
            self.assertIn("notes", hub.navigation)
            self.assertIn("clipboard", hub.navigation)
            self.assertEqual(preferences.navigation(preferences.read())["hidden"], [])
            self.assertEqual(preferences.navigation(preferences.read())["removed"], [])
            group = next(item for item in nav.Children if AutomationProperties.GetName(item) == "Tools")
            click(group)
            self.assertEqual(hub.navigation["automation"].Parent.Parent.Visibility, Visibility.Visible)

        for style in ("glass", "material"):
            with self.subTest(style=style):
                self.run_in_hub(check, style)

    def test_sidebar_group_animation_reverses_and_menu_uses_theme(self):
        def check(hub):
            from System import TimeSpan
            from System.Windows import RoutedEventArgs, Visibility
            from System.Windows.Automation import AutomationProperties
            from System.Windows.Controls import Button
            from System.Windows.Threading import Dispatcher, DispatcherFrame, DispatcherTimer

            def wait_for_layout(milliseconds):
                frame = DispatcherFrame()
                timer = DispatcherTimer()
                timer.Interval = TimeSpan.FromMilliseconds(milliseconds)

                def stop(*_):
                    timer.Stop()
                    frame.Continue = False

                timer.Tick += stop
                timer.Start()
                Dispatcher.PushFrame(frame)

            window = hub.window
            window.ShowActivated = False
            window.ShowInTaskbar = False
            window.Opacity = 0
            window.Show()
            wait_for_layout(25)
            nav = hub.widget("Nav")
            group = next(item for item in nav.Children if AutomationProperties.GetName(item) == "Tools")
            viewport = hub.navigation["automation"].Parent.Parent.Parent
            arrow = group.Content.Children[0].RenderTransform
            height = viewport.ActualHeight
            self.assertGreater(height, 0)
            self.assertEqual(arrow.Angle, 90)

            def click_group():
                group.RaiseEvent(RoutedEventArgs(Button.ClickEvent))

            with patch.object(hub, "motion_enabled", return_value=True):
                click_group()
                self.assertEqual(viewport.Visibility, Visibility.Visible)
                self.assertTrue(viewport.HasAnimatedProperties)
                self.assertTrue(arrow.HasAnimatedProperties)
                click_group()
                wait_for_layout(275)
                self.assertEqual(viewport.Visibility, Visibility.Visible)
                self.assertEqual(viewport.ActualHeight, height)
                self.assertEqual(arrow.Angle, 90)
                click_group()
                wait_for_layout(275)
                self.assertEqual(viewport.Visibility, Visibility.Collapsed)
                self.assertEqual(arrow.Angle, 0)

            click_group()
            self.assertEqual(viewport.Visibility, Visibility.Visible)
            self.assertEqual(arrow.Angle, 90)

            row = hub.navigation["notes"].Parent
            menu = row.ContextMenu
            menu.PlacementTarget = row
            menu.Opacity = 0
            menu.IsOpen = True
            try:
                wait_for_layout(25)
                surface = menu.Template.FindName("MenuSurface", menu)
                self.assertEqual(surface.Background.Color, window.Resources["Layer"].Color)
                for item in menu.Items:
                    self.assertIsNotNone(item.Template.FindName("MenuRow", item))
                    self.assertEqual(item.Icon.Stroke.Color, window.Resources["Ink"].Color)
            finally:
                menu.IsOpen = False

        for style in ("glass", "material"):
            with self.subTest(style=style):
                self.run_in_hub(check, style)

    def test_window_opacity_preserves_text_and_controls_the_acrylic(self):
        def check(hub):
            from System.Windows.Automation import AutomationProperties
            from System.Windows.Controls import CheckBox, Grid, Slider
            from System.Windows.Media import RadialGradientBrush
            from tools import preferences

            hub.go("settings")
            controls = hub.current.panel.Children
            slider = next(child for row in controls if isinstance(row, Grid) for child in row.Children
                          if isinstance(child, Slider) and AutomationProperties.GetName(child) == "Window opacity")
            window_glass = next(item for item in controls if isinstance(item, CheckBox)
                                and item.Content == "Translucent window")
            self.assertEqual((slider.Minimum, slider.Maximum), (1, 100))
            slider.Value = 1
            resources = hub.window.Resources
            self.assertLess(resources["Tint"].Color.A, 5)
            self.assertLess(resources["GlassPanelFill"].Color.A, 6)
            self.assertEqual(resources["Ink"].Color.A, 255)
            self.assertEqual(preferences.read()["window-opacity"], "1")
            glow = resources["GlassCaptionLight"]
            self.assertIsInstance(glow, RadialGradientBrush)
            self.assertEqual(glow.GradientStops[glow.GradientStops.Count - 1].Color.A, 0)

            slider.Value = 100
            self.assertEqual(resources["Tint"].Color.A, 255)
            slider.Value = 1
            window_glass.IsChecked = False
            self.assertFalse(slider.IsEnabled)
            self.assertEqual(resources["Tint"].Color.A, 255)

        self.run_in_hub(check, "glass")
