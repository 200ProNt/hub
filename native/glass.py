"""Ресурсы и ползунки оформления Liquid Glass."""

from pathlib import Path

import clr
from System import InvalidOperationException
from System.Windows import CornerRadius, GridLength, GridUnitType, Point, Rect, SystemParameters, Thickness, VerticalAlignment
from System.Windows.Automation import AutomationProperties
from System.Windows.Controls import ColumnDefinition, ContentControl, Grid, Slider, StackPanel
from System.Windows.Media import Color, Colors, GradientStop, LinearGradientBrush, RadialGradientBrush, RenderCapability, SolidColorBrush
from System.Windows.Media.Effects import DropShadowEffect, RenderingBias

from tools import preferences
from tools.i18n import tr

from .widgets import label, make

BASE_WINDOW_OPACITY = preferences.GLASS_VALUES["window-opacity"][2]


def window_colors(colors, opacity):
    if opacity == 100:
        colors["Tint"] = colors["Solid"]
        return
    colors["Tint"] = f"#{round(255 * opacity / 100):02X}{colors['Tint'][-6:]}"
    for key in ("Glass", "Field"):
        color = colors[key]
        alpha = int(color[1:3], 16)
        colors[key] = f"#{round(alpha * min(1, opacity / BASE_WINDOW_OPACITY)):02X}{color[-6:]}"


def apply_surfaces(resources, style, settings, window_opacity=100):
    glass = style == "glass"
    width = 1 if glass else 0
    panel, feature, rim = (resources[key] for key in ("Layer", "Feature", "Edge"))
    chrome = resources["Glass"]
    inset = bevel = shadow = caption_light = ambient = None
    if glass:
        width = preferences.glass_value("glass-rim-width", settings.get("glass-rim-width")) / 2
        opacity = 100 - preferences.glass_value("glass-transparency", settings.get("glass-transparency"))
        light = preferences.glass_value("glass-rim-light", settings.get("glass-rim-light"))
        strength = preferences.glass_value("glass-shadow", settings.get("glass-shadow"))
        base = panel.Color
        if SystemParameters.HighContrast:
            opacity, strength, light = 100, 0, 0
        alpha = round(opacity * 255 / 100 * min(1, window_opacity / BASE_WINDOW_OPACITY))
        fill = Color.FromArgb(alpha, base.R, base.G, base.B)
        cooler = chrome.Color
        chrome = LinearGradientBrush(Color.FromArgb(alpha, cooler.R, cooler.G, cooler.B), fill,
                                     Point(0, 0), Point(1, 1))
        panel = feature = SolidColorBrush(fill)
        edge = rim.Color
        rim = LinearGradientBrush(Color.FromArgb(round(255 * light / 100), 255, 255, 255),
                                  Color.FromArgb(round(edge.A * light / 120), edge.R, edge.G, edge.B),
                                  Point(0, 0), Point(1, 1))
        rim.GradientStops.Add(GradientStop(Color.FromArgb(round(light * .6), edge.R, edge.G, edge.B), .57))
        if light and width:
            inset = LinearGradientBrush(Color.FromArgb(round(light * 1.15), 255, 255, 255),
                                        Color.FromArgb(round(light * .45), 0, 12, 24), Point(0, 0), Point(1, 1))
            inset.GradientStops.Add(GradientStop(Colors.Transparent, .52))
            bevel = LinearGradientBrush(Color.FromArgb(round(light * .58), 233, 248, 255),
                                        Color.FromArgb(round(light * .7), 12, 30, 52), Point(0, 0), Point(1, 1))
            bevel.GradientStops.Add(GradientStop(Colors.Transparent, .42))
            bevel.GradientStops.Add(GradientStop(Colors.Transparent, .74))
        if strength:
            shadow = make(DropShadowEffect, Color=Colors.Black, Opacity=strength / 100, BlurRadius=18,
                          ShadowDepth=5, Direction=270, RenderingBias=RenderingBias.Performance)
            shadow.Freeze()
        if not SystemParameters.HighContrast:
            accent = resources["Accent"].Color
            ambient = make(RadialGradientBrush, Center=Point(.24, .12), GradientOrigin=Point(.18, .04),
                           RadiusX=.78, RadiusY=.72)
            ambient.GradientStops.Add(GradientStop(Color.FromArgb(38, accent.R, accent.G, accent.B), 0))
            ambient.GradientStops.Add(GradientStop(Colors.Transparent, 1))
            caption_light = make(RadialGradientBrush, Center=Point(.53, .5), GradientOrigin=Point(.57, .41),
                                 RadiusX=.47, RadiusY=.5)
            caption_light.GradientStops.Add(GradientStop(Color.FromArgb(73, accent.R, accent.G, accent.B), 0))
            caption_light.GradientStops.Add(GradientStop(Color.FromArgb(28, 235, 248, 255), .46))
            caption_light.GradientStops.Add(GradientStop(Colors.Transparent, 1))

    resources["GlassPanelFill"] = panel
    resources["GlassFeature"] = feature
    resources["ChromeFill"] = chrome
    resources["GlassRim"] = rim
    resources["PanelStroke"] = Thickness(width)
    resources["DialogStroke"] = Thickness(width if glass else 1)
    resources["GlassInset"] = inset
    resources["GlassInsetOffset"] = Thickness(width + 1)
    resources["GlassInsetRadius"] = CornerRadius(max(0, resources["PanelRadius"].TopLeft - width - 1))
    resources["GlassBevel"] = bevel
    resources["GlassBevelWidth"] = Thickness(width * 2.5)
    resources["GlassShadow"] = shadow
    resources["GlassCaptionLight"] = caption_light
    resources["GlassAmbient"] = ambient


def install_caption_lenses(window):
    assets = Path(__file__).parent / "caption-glass"
    library = assets / "Hub.CaptionGlass.dll"
    bytecode = assets / "CaptionGlass.ps"
    if not library.is_file() or not bytecode.is_file():
        return
    try:
        clr.AddReference(str(library))
        from Hub import CaptionGlass
        shader = CaptionGlass.Load(str(bytecode))
    except Exception:
        return
    def add_lenses(scene, group):
        def update(*_):
            enabled = (scene.Background is not None and not SystemParameters.HighContrast
                       and RenderCapability.IsPixelShaderVersionSupported(2, 0))
            for button in group.Children:
                lens = button.Template.FindName("CaptionLens", button) if button.Template else None
                if lens is None or lens.ActualWidth <= 0 or lens.ActualHeight <= 0:
                    continue
                if not enabled:
                    if lens.Effect is not None:
                        lens.Opacity = 0
                        lens.Effect = None
                    continue
                try:
                    bounds = lens.TransformToVisual(scene).TransformBounds(
                        Rect(0, 0, lens.ActualWidth, lens.ActualHeight))
                    if lens.Effect is None:
                        lens.Effect = CaptionGlass(shader, scene, bounds)
                        lens.Opacity = 1
                    else:
                        lens.Effect.SetBounds(bounds)
                except InvalidOperationException:
                    # The template can be detached while the theme changes.
                    lens.Opacity = 0
                    lens.Effect = None
        group.LayoutUpdated += update

    add_lenses(window.FindName("GlassCaptionBackdrop"), window.FindName("WindowActions"))
    add_lenses(window.FindName("GlassSearchBackdrop"), window.FindName("TopBar"))


def window_opacity_slider(page, enabled):
    return glass_slider(page, page.panel, "window-opacity", tr("Window opacity", "Непрозрачность окна"),
                        enabled=enabled)


def glass_sliders(page):
    page.section(tr("Liquid Glass surfaces", "Панели Liquid Glass"))
    rows = StackPanel()
    panel = make(ContentControl, Content=rows, Padding=Thickness(12, 4, 12, 4), Margin=Thickness(0, 0, 0, 8))
    panel.SetResourceReference(ContentControl.StyleProperty, "GlassPanel")
    page.add(panel)
    for key, title, half_steps in (
        ("glass-transparency", tr("Panel transparency", "Прозрачность панели"), False),
        ("glass-rim-width", tr("Highlight thickness", "Толщина блика"), True),
        ("glass-rim-light", tr("Highlight brightness", "Яркость блика"), False),
        ("glass-shadow", tr("Shadow strength", "Сила тени"), False),
    ):
        glass_slider(page, rows, key, title, half_steps)


def glass_slider(page, rows, key, title, half_steps=False, *, enabled=True):
    hub = page.hub
    low, high, _ = preferences.GLASS_VALUES[key]
    initial = preferences.glass_value(key, hub.settings.get(key))
    step = 0.5 if half_steps else 1
    slider = make(Slider, Minimum=low * step, Maximum=high * step, Value=initial * step,
                  SmallChange=step, LargeChange=step * 4, TickFrequency=step,
                  IsSnapToTickEnabled=True, IsMoveToPointEnabled=True, MinWidth=80, MinHeight=24,
                  IsEnabled=enabled and not SystemParameters.HighContrast, VerticalAlignment=VerticalAlignment.Center)
    AutomationProperties.SetName(slider, title)
    caption = label(title, 13)
    caption.VerticalAlignment = VerticalAlignment.Center
    caption.Margin = Thickness(0, 0, 8, 0)
    amount = label("", 13, muted=True)
    amount.VerticalAlignment = VerticalAlignment.Center
    amount.Margin = Thickness(10, 0, 0, 0)
    unit = tr(" DIP", " пкс") if half_steps else "%"
    row = make(Grid, MinHeight=33)
    for width in (GridLength(1, GridUnitType.Star), GridLength(2, GridUnitType.Star), GridLength(66)):
        row.ColumnDefinitions.Add(make(ColumnDefinition, Width=width))
    for column, control in enumerate((caption, slider, amount)):
        Grid.SetColumn(control, column)
        row.Children.Add(control)
    rows.Children.Add(row)
    amount.Text = f"{slider.Value:g}{unit}"

    def changed(sender, _):
        number = f"{round(sender.Value / step)}"
        amount.Text = f"{sender.Value:g}{unit}"
        if hub.settings.get(key) != number:
            if key == "window-opacity":
                hub.change_settings(**{key: number})
            else:
                hub.settings = preferences.update({key: number})
                apply_surfaces(hub.window.Resources, "glass", hub.settings, hub.window_opacity)

    slider.ValueChanged += changed
    return slider
