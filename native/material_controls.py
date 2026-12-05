"""Компоненты Material Design 3 для WPF. Сборки NuGet 5.4.0, Behaviors 1.1.142."""
from pathlib import Path

import clr
from System import EventHandler, Uri
from System.ComponentModel import DependencyPropertyDescriptor
from System.Windows import EventSetter, FrameworkElement, HorizontalAlignment, ResizeMode, ResourceDictionary
from System.Windows import RoutedEventHandler, SizeToContent, Style, TextWrapping, Thickness, UIElement, Window, WindowStartupLocation
from System.Windows.Controls import Button, CheckBox, ComboBox, ComboBoxItem, ContentControl, ListBox, ListBoxItem
from System.Windows.Controls import Orientation, ScrollViewer, Slider, StackPanel, TextBlock, TextBox
from System.Windows.Input import Key, Mouse, MouseButtonState
from System.Windows.Markup import XamlReader
from System.Windows.Media import BrushConverter, Brushes, FontFamily, SolidColorBrush
from System.Windows.Media.Animation import CubicEase, DoubleAnimation, EasingMode, FillBehavior

from .palettes import material_colors
from .widgets import make
from tools.i18n import tr

ASSETS = Path(__file__).with_name("material")
for assembly in ("Microsoft.Xaml.Behaviors", "MaterialDesignColors", "MaterialDesignThemes.Wpf"):
    clr.AddReference(str(ASSETS / (assembly + ".dll")))

from MaterialDesignThemes.Wpf import BaseTheme, CustomColorTheme, RippleAssist, TransitionAssist


class MaterialControls:
    def __init__(self, window):
        self.window = window
        self.theme = CustomColorTheme()
        defaults = ResourceDictionary()
        defaults.Source = Uri("pack://application:,,,/MaterialDesignThemes.Wpf;component/Themes/MaterialDesign3.Defaults.xaml")
        self.dictionary = ResourceDictionary()
        self.dictionary.MergedDictionaries.Add(self.theme)
        self.dictionary.MergedDictionaries.Add(defaults)
        self.tokens = XamlReader.Parse((ASSETS / "tokens.xaml").read_text(encoding="utf-8"))
        self.tokens["M3.Type.FontFamily"] = FontFamily(Uri((ASSETS.parents[1] / "web/fonts").as_uri() + "/"), "./#Roboto")
        self.dictionary.MergedDictionaries.Add(self.tokens)
        components = [XamlReader.Parse((ASSETS / file).read_text(encoding="utf-8"))
                      for file in ("controls.xaml", "fields.xaml", "selection.xaml")]
        for component in components:
            self.dictionary.MergedDictionaries.Add(component)
        self.original_font = window.FontFamily
        self.original_size = window.FontSize
        self.motion = True
        self.states = {}
        self.loaded = RoutedEventHandler(self.mount_state)
        self.unloaded = RoutedEventHandler(self.unmount_state)
        self.choice_highlight = DependencyPropertyDescriptor.FromProperty(
            ComboBoxItem.IsHighlightedProperty, clr.GetClrType(ComboBoxItem))
        self.choice_changed = EventHandler(self.refresh_state)
        self.styles = {
            "ActiveControl": self.interactive(Button, "M3.OutlinedButton"),
            "ActivePrimary": self.interactive(Button, "M3.FilledButton"),
            "ActiveNavigation": self.interactive(Button, "M3.Navigation"),
            "ActiveText": self.interactive(Button, "M3.TextButton"),
            "ActiveTonal": self.interactive(Button, "M3.TonalButton"),
            "ActiveSearch": self.interactive(Button, "M3.Search"),
            "ActiveCard": self.dictionary["M3.Card"],
            "ActiveRail": self.dictionary["M3.Rail"],
            "ActiveDialog": self.dictionary["M3.Dialog"],
            "ActiveDialogTitle": self.dictionary["M3.Title"],
            "ActiveDialogHint": self.dictionary["M3.BodyMuted"],
            clr.GetClrType(TextBox): self.interactive(TextBox, "M3.Field"),
            clr.GetClrType(ComboBox): self.interactive(ComboBox, "M3.Combo"),
            clr.GetClrType(ComboBoxItem): self.interactive(ComboBoxItem, "M3.ChoiceItem"),
            clr.GetClrType(CheckBox): self.interactive(CheckBox, "M3.Toggle"),
            clr.GetClrType(Slider): defaults["MaterialDesignSlider"],
            clr.GetClrType(ListBox): self.dictionary["M3.List"],
            clr.GetClrType(ListBoxItem): self.interactive(ListBoxItem, "M3.ListItem"),
            clr.GetClrType(TextBlock): self.dictionary["M3.Body"],
        }
        self.switch = self.interactive(CheckBox, "M3.Switch")
        resources = window.Resources
        self.original = {key: resources[key] for key in self.styles}

    def interactive(self, control, key):
        style = Style(clr.GetClrType(control), self.dictionary[key])
        style.Setters.Add(EventSetter(FrameworkElement.LoadedEvent, self.loaded))
        style.Setters.Add(EventSetter(FrameworkElement.UnloadedEvent, self.unloaded))
        return style

    def mount_state(self, control, _):
        if control in self.states:
            return
        self.states[control] = False
        control.MouseEnter += self.refresh_state
        control.MouseLeave += self.refresh_state
        control.IsKeyboardFocusWithinChanged += self.refresh_state
        control.IsEnabledChanged += self.refresh_state
        control.PreviewMouseLeftButtonDown += self.refresh_state
        control.PreviewMouseLeftButtonUp += self.refresh_state
        control.PreviewKeyDown += self.key_state
        control.PreviewKeyUp += self.key_state
        if isinstance(control, ComboBoxItem):
            self.choice_highlight.AddValueChanged(control, self.choice_changed)
        self.refresh_state(control, None)

    def unmount_state(self, control, _):
        if control not in self.states:
            return
        del self.states[control]
        control.MouseEnter -= self.refresh_state
        control.MouseLeave -= self.refresh_state
        control.IsKeyboardFocusWithinChanged -= self.refresh_state
        control.IsEnabledChanged -= self.refresh_state
        control.PreviewMouseLeftButtonDown -= self.refresh_state
        control.PreviewMouseLeftButtonUp -= self.refresh_state
        control.PreviewKeyDown -= self.key_state
        control.PreviewKeyUp -= self.key_state
        if isinstance(control, ComboBoxItem):
            self.choice_highlight.RemoveValueChanged(control, self.choice_changed)

    def key_state(self, control, event):
        if isinstance(control, (Button, CheckBox)) and event.Key in (Key.Space, Key.Enter):
            self.states[control] = event.IsDown
            self.refresh_state(control, event)

    def refresh_state(self, control, _):
        layer = control.Template.FindName("M3State", control) if control.Template else None
        if layer is None:
            return
        opacity = 0.0
        if not control.IsKeyboardFocusWithin:
            self.states[control] = False
        if control.IsEnabled:
            if self.states.get(control) or (
                    control.IsMouseOver and Mouse.LeftButton == MouseButtonState.Pressed):
                opacity = self.tokens["M3.State.Pressed"]
            elif control.IsKeyboardFocusWithin:
                opacity = self.tokens["M3.State.Focus"]
            elif control.IsMouseOver or isinstance(control, ComboBoxItem) and control.IsHighlighted:
                opacity = self.tokens["M3.State.Hover"]
        if layer.GetAnimationBaseValue(UIElement.OpacityProperty) == opacity:
            return
        before = layer.Opacity
        layer.Opacity = opacity
        animation = None
        if self.motion:
            animation = DoubleAnimation(before, opacity, self.tokens["M3.Motion.State"])
            animation.EasingFunction = make(CubicEase, EasingMode=EasingMode.EaseOut)
            animation.FillBehavior = FillBehavior.Stop
        layer.BeginAnimation(UIElement.OpacityProperty, animation)

    def apply(self, enabled, dark, motion, accent, system_accent):
        resources = self.window.Resources
        self.motion = motion
        if enabled:
            converter = BrushConverter()
            for role, value in material_colors("dark" if dark else "light", accent, system_accent).items():
                brush = converter.ConvertFromString(value)
                brush.Freeze()
                self.tokens["M3.Color." + role] = brush
            self.tokens["M3.Transparent"] = Brushes.Transparent
            disabled = SolidColorBrush(self.tokens["M3.Color.onSurface"].Color)
            disabled.Opacity = self.tokens["M3.State.DisabledContainer"]
            disabled.Freeze()
            self.tokens["M3.DisabledContainer"] = disabled
            self.theme.BaseTheme = BaseTheme.Dark if dark else BaseTheme.Light
            self.theme.PrimaryColor = self.tokens["M3.Color.primary"].Color
            self.theme.SecondaryColor = self.tokens["M3.Color.secondary"].Color
            if not resources.MergedDictionaries.Contains(self.dictionary):
                resources.MergedDictionaries.Add(self.dictionary)
            for name, role in (("Foreground", "onSurface"), ("ForegroundLight", "onSurfaceVariant"),
                               ("Background", "surface"), ("Primary.Foreground", "onPrimary"),
                               ("TextBox.FilledBackground", "surfaceContainerHighest"),
                               ("ComboBox.FilledBackground", "surfaceContainerHighest"),
                               ("ComboBox.DropDown.Background", "surfaceContainerLow")):
                self.dictionary["MaterialDesign.Brush." + name] = self.tokens["M3.Color." + role]
            self.window.SetResourceReference(Window.FontFamilyProperty, "M3.Type.FontFamily")
            self.window.SetResourceReference(Window.FontSizeProperty, "M3.Type.BodyMedium.Size")
        elif resources.MergedDictionaries.Contains(self.dictionary):
            for control in tuple(self.states):
                self.unmount_state(control, None)
            resources.MergedDictionaries.Remove(self.dictionary)
            self.window.FontFamily = self.original_font
            self.window.FontSize = self.original_size
        for key, style in (self.styles if enabled else self.original).items():
            resources[key] = style
        RippleAssist.SetIsDisabled(self.window, not motion)
        TransitionAssist.SetDisableTransitions(self.window, not motion)

    def confirm(self, title, body, *, confirmation=True):
        dialog = make(Window, Owner=self.window, Title=title, Width=440, MaxHeight=max(240, self.window.ActualHeight),
                      SizeToContent=SizeToContent.Height, ResizeMode=ResizeMode.NoResize,
                      ShowInTaskbar=False, WindowStartupLocation=WindowStartupLocation.CenterOwner)
        dialog.Resources.MergedDictionaries.Add(self.dictionary)
        dialog.SetResourceReference(Window.BackgroundProperty, "M3.Color.surface")
        dialog.SetResourceReference(Window.FontFamilyProperty, "M3.Type.FontFamily")
        content = StackPanel()
        heading = make(TextBlock, Text=title, TextWrapping=TextWrapping.Wrap)
        heading.SetResourceReference(TextBlock.StyleProperty, "M3.Title")
        message = make(TextBlock, Text=body, TextWrapping=TextWrapping.Wrap, Margin=Thickness(0, 12, 0, 18))
        message.SetResourceReference(TextBlock.StyleProperty, "M3.Body")
        content.Children.Add(heading)
        content.Children.Add(message)
        buttons = make(StackPanel, Orientation=Orientation.Horizontal, HorizontalAlignment=HorizontalAlignment.Right)
        cancel = make(Button, Content=tr("No", "Нет") if confirmation else tr("OK", "ОК"),
                      Style=self.styles["ActiveText"], IsCancel=True, IsDefault=True)
        buttons.Children.Add(cancel)
        if confirmation:
            accept = make(Button, Content=tr("Yes", "Да"), Style=self.styles["ActiveTonal"])
            accept.Click += lambda *_: setattr(dialog, "DialogResult", True)
            buttons.Children.Add(accept)
        content.Children.Add(buttons)
        dialog.Content = make(ContentControl, Content=make(ScrollViewer, Content=content),
                              Padding=Thickness(24), Margin=Thickness(12), Style=self.dictionary["M3.Dialog"])
        def loaded(*_):
            cancel.Focus()
            if self.motion:
                animation = DoubleAnimation(.72, 1, self.tokens["M3.Motion.State"])
                animation.EasingFunction = make(CubicEase, EasingMode=EasingMode.EaseOut)
                content.BeginAnimation(UIElement.OpacityProperty, animation)

        dialog.Loaded += loaded
        return dialog.ShowDialog() is True
