import unittest

from native.palettes import ACCENTS, MATERIAL_ROLES, material_colors, palette


class PaletteTests(unittest.TestCase):
    def test_material_tokens_cover_both_color_schemes(self):
        light = material_colors("light", "ocean")
        dark = material_colors("dark", "ocean")
        self.assertEqual(len(MATERIAL_ROLES), 26)
        self.assertEqual(set(light), set(MATERIAL_ROLES))
        self.assertEqual(set(dark), set(light))
        for key in ("primary", "onPrimary", "tertiary", "error", "surfaceContainerLowest", "surfaceContainerHighest"):
            self.assertRegex(light[key], r"^#[0-9a-fA-F]{6}$")
            self.assertNotEqual(light[key], dark[key], key)
        self.assertEqual(palette("material", "light", "ocean")["Field"], light["surfaceContainerHighest"])

    def test_presets_and_accents_change_the_whole_surface(self):
        for style, mode in ((s, m) for s in ("glass", "material") for m in ("light", "dark")):
            default = palette(style, mode, None)
            other = palette("glass" if style == "material" else "material", mode, None)
            for key in ("Tint", "Glass", "Layer", "Field", "Track", "Selected"):
                self.assertNotEqual(default[key], other[key], (style, mode, key))
            for accent in ACCENTS:
                themed = palette(style, mode, accent)
                for key in ("Accent", "Glass", "Field", "Hover", "Selected", "Track"):
                    self.assertNotEqual(themed[key], default[key], (style, mode, accent, key))

    def test_system_accent_and_explicit_override(self):
        for mode in ("light", "dark"):
            def colors(system, accent=None):
                return palette("material", mode, accent, system)
            self.assertNotEqual(colors("#0078D4")["Selected"], colors("#DC7010")["Selected"])
            self.assertEqual(colors("#0078D4", "pink"), colors("#DC7010", "pink"))

    def test_material_text_contrast_in_enabled_states(self):
        def rgb(code):
            return tuple(int(code[index:index + 2], 16) / 255 for index in (1, 3, 5))

        def luminance(rgb):
            red, green, blue = (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in rgb)
            return .2126 * red + .7152 * green + .0722 * blue

        for mode in ("light", "dark"):
            for accent in (None, *ACCENTS):
                palette = material_colors(mode, accent)
                for background, foreground in (
                    ("primary", "onPrimary"), ("secondaryContainer", "onSecondaryContainer"),
                    ("surface", "primary"), ("surfaceContainer", "onSurfaceVariant"),
                    ("surfaceContainerHighest", "onSurface"), ("surfaceContainerHigh", "onSurface"),
                    ("surfaceContainerLow", "onSurface"),
                ):
                    text = rgb(palette[foreground])
                    fill = rgb(palette[background])
                    for opacity in (0, .08, .10):
                        layer = [bg * (1 - opacity) + fg * opacity for bg, fg in zip(fill, text)]
                        levels = sorted((luminance(layer), luminance(text)))
                        self.assertGreaterEqual((levels[1] + .05) / (levels[0] + .05), 4.5,
                                                (mode, accent, background, foreground, opacity))
