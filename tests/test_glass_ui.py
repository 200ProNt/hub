import sys
import unittest
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "win32", "WPF requires Windows")
class GlassThemeTests(unittest.TestCase):
    def test_sliders_update_only_glass_resources_and_keep_text_readable(self):
        from native.ui import ApartmentState, HubWindow, Page, Thread, ThreadStart
        from native.palettes import ACCENTS
        from System.Windows import DependencyObject, LogicalTreeHelper
        from System.Windows.Automation import AutomationProperties
        from System.Windows.Controls import Slider

        def find_sliders(element):
            if isinstance(element, Slider):
                yield element
            else:
                for child in LogicalTreeHelper.GetChildren(element):
                    if isinstance(child, DependencyObject):
                        yield from find_sliders(child)

        def luminance(rgb):
            rgb = [channel / 255 for channel in rgb]
            red, green, blue = (value / 12.92 if value <= .04045 else ((value + .055) / 1.055) ** 2.4
                                for value in rgb)
            return .2126 * red + .7152 * green + .0722 * blue

        def channels(color):
            return color.R, color.G, color.B

        errors = []

        def check():
            state = {"hub-style": "glass", "hub-theme": "dark", "hub-motion": "off", "desktop-glass": "off"}

            def save(values):
                state.update(values)
                return state.copy()

            try:
                with (patch("native.ui.preferences.read", side_effect=state.copy),
                      patch("native.ui.preferences.update", side_effect=save),
                      patch("native.ui.acrylic", return_value=False) as acrylic,
                      patch.object(Page, "run")):
                    hub = HubWindow(1, "test", "")
                    try:
                        hub.go("settings")
                        sliders = list(find_sliders(hub.current.panel))
                        self.assertEqual(len(sliders), 5)
                        window = next(slider for slider in sliders
                                      if AutomationProperties.GetName(slider) == "Window opacity")
                        self.assertFalse(window.IsEnabled)
                        sliders.remove(window)
                        calls_before = acrylic.call_count
                        for slider, value in zip(sliders, (sliders[0].Maximum, 2.5, 85, 49)):
                            slider.Value = value
                        resources = hub.window.Resources
                        self.assertEqual(state["glass-rim-width"], "5")
                        self.assertEqual(resources["PanelStroke"].Left, 2.5)
                        self.assertEqual(resources["GlassRim"].GradientStops[0].Color.A, 217)
                        self.assertEqual(resources["GlassBevelWidth"].Left, 6.25)
                        self.assertIsNotNone(resources["GlassAmbient"])
                        self.assertAlmostEqual(resources["GlassShadow"].Opacity, 0.49)
                        self.assertEqual(resources["Tint"].Color.A, 255)
                        self.assertEqual(acrylic.call_count, calls_before)

                        for mode in ("light", "dark"):
                            for accent in ("", *ACCENTS):
                                state.update({"hub-theme": mode, "hub-accent": accent})
                                hub.apply_theme()
                                palette = [resources["GlassPanelFill"].Color, *(
                                    stop.Color for stop in resources["ChromeFill"].GradientStops)]
                                for surface in palette:
                                    for backdrop in (0, 255):
                                        alpha = surface.A / 255
                                        background = luminance([channel * alpha + backdrop * (1 - alpha)
                                                                for channel in channels(surface)])
                                        for key in ("Ink", "Muted"):
                                            foreground = luminance(channels(resources[key].Color))
                                            self.assertGreaterEqual(
                                                (max(foreground, background) + .05) /
                                                (min(foreground, background) + .05), 4.5, (mode, accent, key))

                        state["hub-style"] = "material"
                        hub.apply_theme()
                        hub.go("settings")
                        self.assertFalse(list(find_sliders(hub.current.panel)))
                        self.assertIsNone(resources["GlassShadow"])
                        self.assertIsNone(resources["GlassBevel"])
                        self.assertIsNone(resources["GlassAmbient"])
                        self.assertEqual(resources["PanelStroke"].Left, 0)
                    finally:
                        hub.window.Close()
            except BaseException as error:
                errors.append(error)

        thread = Thread(ThreadStart(check))
        thread.SetApartmentState(ApartmentState.STA)
        thread.Start()
        thread.Join()
        if errors:
            raise errors[0]
