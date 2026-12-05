"""Группы бокового меню и восстановление скрытых разделов."""

from math import isnan

from System.Windows import HorizontalAlignment, Point, Size, Thickness, VerticalAlignment, Visibility
from System.Windows.Automation import AutomationProperties
from System.Windows.Controls import Border, Button, ContextMenu, Dock, DockPanel, Grid, MenuItem, StackPanel, TabControl, TabItem
from System.Windows.Data import Binding
from System.Windows.Media import Brushes, RotateTransform

from tools import preferences
from tools.i18n import tr
from tools.registry import NAV_GROUPS

from .widgets import glyph, label, make


def build(hub, titles, tool_title):
    nav = hub.widget("Nav")
    footer = hub.widget("NavFoot")
    nav.Children.Clear()
    footer.Children.Clear()
    hub.navigation.clear()
    hub.nav_labels.clear()
    state = preferences.navigation(hub.settings)

    def set_state():
        hub.settings = preferences.update({"navigation": state})

    def move(tool, destination):
        for key in ("pinned", "hidden", "removed"):
            if tool in state[key]:
                state[key].remove(tool)
        if destination:
            state[destination].append(tool)
        set_state()
        build(hub, titles, tool_title)
        hub.resize()
        if hub.active == tool and destination in ("hidden", "removed"):
            hub.go("home" if "home" in hub.navigation else "settings")
        else:
            hub.select_navigation()
            refresh = getattr(hub.current, "refresh_sidebar_recovery", None)
            if refresh and destination in ("hidden", "removed"):
                refresh()
        hub.navigation.get(tool, hub.navigation["settings"]).Focus()

    def add_tool(panel, tool):
        title = tool_title(tool)[0]
        button = hub.nav_button(title, titles[tool]["icon"], lambda: hub.go(tool))
        hub.navigation[tool] = button
        pinned = tool in state["pinned"]
        pin_label = tr("Unpin", "Открепить") if pinned else tr("Pin", "Закрепить")
        pin_action = lambda: move(tool, None if pinned else "pinned")
        menu = make(ContextMenu, Style=hub.window.FindResource("SidebarContextMenu"))
        item_style = hub.window.FindResource("SidebarMenuItem")
        for caption, icon, callback in (
            (pin_label, "pin", pin_action),
            (tr("Hide", "Скрыть"), "hide", lambda: move(tool, "hidden")),
            (tr("Remove", "Удалить"), "close", lambda: move(tool, "removed")),
        ):
            item = make(MenuItem, Header=caption, Icon=glyph(icon, 14), Style=item_style)
            def invoke(_sender, _event, handler=callback):
                try:
                    handler()
                except OSError as error:
                    hub.notice(str(error))

            item.Click += invoke
            menu.Items.Add(item)
        row = make(Grid, ContextMenu=menu)
        row.Children.Add(button)
        pin = hub.button(f"{pin_label} · {title}", pin_action, "Text")
        pin.Width = 22
        pin.Height = 22
        pin.MinWidth = pin.MinHeight = 0
        pin.Padding = Thickness(0)
        pin.Background = Brushes.Transparent
        pin.BorderThickness = Thickness(0)
        pin.Margin = Thickness(0, 0, 2, 0)
        pin.HorizontalAlignment = HorizontalAlignment.Right
        pin.VerticalAlignment = VerticalAlignment.Center
        pin.ToolTip = pin_label
        mark = glyph("pin", 13)
        if pinned:
            binding = Binding("Stroke")
            binding.Source = mark
            mark.SetBinding(type(mark).FillProperty, binding)
        pin.Content = mark
        row.Children.Add(pin)

        def show_pin(*_):
            pin.Visibility = Visibility.Visible if pinned or row.IsMouseOver or row.IsKeyboardFocusWithin else Visibility.Hidden

        row.MouseEnter += show_pin
        row.MouseLeave += show_pin
        row.IsKeyboardFocusWithinChanged += show_pin
        show_pin()
        panel.Children.Add(row)

    def add_group(group, title, icon, entries):
        content = StackPanel()
        viewport = make(Border, Child=content, ClipToBounds=True)
        heading = make(DockPanel, LastChildFill=True)
        arrow = glyph("chevron", 10, "Muted")
        rotation = RotateTransform()
        arrow.RenderTransform = rotation
        arrow.RenderTransformOrigin = Point(.5, .5)
        DockPanel.SetDock(arrow, Dock.Right)
        heading.Children.Add(arrow)
        mark = glyph(icon, 14, "Muted")
        DockPanel.SetDock(mark, Dock.Left)
        heading.Children.Add(mark)
        caption = label(title, 11, True)
        caption.Margin = Thickness(6, 0, 3, 0)
        heading.Children.Add(caption)
        hub.nav_labels.append(caption)

        revision = 0

        def show_group(animate=False):
            nonlocal revision
            revision += 1
            current = revision
            collapsed = group in state["collapsed"]
            angle = 0 if collapsed else 90
            AutomationProperties.SetItemStatus(
                header, tr("Collapsed", "Свёрнуто") if collapsed else tr("Expanded", "Развёрнуто"))
            if collapsed and content.IsKeyboardFocusWithin:
                header.Focus()
            content.IsHitTestVisible = not collapsed

            def finish(*_):
                if current != revision:
                    return
                visibility = Visibility.Collapsed if collapsed else Visibility.Visible
                viewport.Visibility = content.Visibility = visibility
                viewport.ClearValue(Border.HeightProperty)
                viewport.BeginAnimation(Border.HeightProperty, None)

            if not (animate and viewport.IsLoaded and hub.motion_enabled()):
                rotation.BeginAnimation(RotateTransform.AngleProperty, None)
                rotation.Angle = angle
                finish()
                return

            start = 0 if viewport.Visibility == Visibility.Collapsed else (
                viewport.ActualHeight if isnan(viewport.Height) else viewport.Height)
            viewport.Visibility = content.Visibility = Visibility.Visible
            end = 0
            if not collapsed:
                content.Measure(Size(nav.ActualWidth, float("inf")))
                end = content.DesiredSize.Height
            old_angle = rotation.Angle
            rotation.Angle = angle
            hub._transition(rotation, RotateTransform.AngleProperty, old_angle, angle, 200)
            viewport.Height = end
            hub._transition(viewport, Border.HeightProperty, start, end, 200, completed=finish)

        def toggle_group():
            if group in state["collapsed"]:
                state["collapsed"].remove(group)
            else:
                state["collapsed"].append(group)
            set_state()
            show_group(animate=True)

        header = hub.button(title, toggle_group, "Text")
        header.Content = heading
        header.Padding = Thickness(7, 4, 7, 4)
        header.Margin = Thickness(0, 5, 0, 2)
        header.MinHeight = 26
        header.Background = Brushes.Transparent
        header.BorderThickness = Thickness(0)
        header.HorizontalContentAlignment = HorizontalAlignment.Stretch
        nav.Children.Add(header)
        nav.Children.Add(viewport)
        for tool in entries:
            add_tool(content, tool)
        show_group()

    visible = set(titles) - set(state["hidden"]) - set(state["removed"])
    pinned = state["pinned"]
    if pinned:
        caption = label(tr("Pinned", "Закреплённое"), 11, True)
        caption.Margin = Thickness(9, 9, 0, 4)
        hub.nav_labels.append(caption)
        nav.Children.Add(caption)
        for tool in pinned:
            add_tool(nav, tool)

    for group, names, icon, tools in NAV_GROUPS:
        entries = [tool for tool in tools if tool in visible and tool not in pinned]
        if entries:
            add_group(group, tr(*names), icon, entries)

    settings = hub.nav_button(tr("Settings", "Настройки"), "settings", lambda: hub.go("settings"))
    hub.navigation["settings"] = settings
    footer.Children.Add(settings)


def mount_recovery(page, titles, tool_title):
    hub = page.hub
    title = page.section(tr("Sidebar", "Боковое меню"))
    tabs = TabControl()
    tabs.SetResourceReference(TabControl.BackgroundProperty, "Glass")
    tabs.SetResourceReference(TabControl.BorderBrushProperty, "Edge")
    page.add(tabs)

    def add_tab(key, caption):
        listing = make(StackPanel, Margin=Thickness(8))
        tab = make(TabItem, Header=caption, Content=listing)
        tab.SetResourceReference(TabItem.StyleProperty, "SidebarRecoveryTab")
        tabs.Items.Add(tab)

        def render():
            state = preferences.navigation(hub.settings)
            listing.Children.Clear()
            if not state[key]:
                listing.Children.Add(label(tr("No sections", "Нет разделов"), 13, True))
                return
            for tool in state[key]:
                name = tool_title(tool)[0]

                def restore(tool=tool):
                    state = preferences.navigation(hub.settings)
                    state[key].remove(tool)
                    hub.settings = preferences.update({"navigation": state})
                    build(hub, titles, tool_title)
                    hub.resize()
                    hub.select_navigation()
                    if not (state["hidden"] or state["removed"]):
                        refresh()
                        hub.navigation["settings"].Focus()
                        return
                    render()
                    if listing.Children.Count and isinstance(listing.Children[0], Button):
                        listing.Children[0].Focus()
                    else:
                        tabs.Focus()

                button = hub.button(f"{tr('Restore', 'Восстановить')} · {name}", restore, "Text")
                button.HorizontalContentAlignment = HorizontalAlignment.Left
                button.ToolTip = tr("Restore to the sidebar", "Вернуть в боковое меню")
                listing.Children.Add(button)

        return render

    hidden = add_tab("hidden", tr("Hidden", "Скрытое"))
    removed = add_tab("removed", tr("Removed", "Удалённое"))

    def refresh():
        state = preferences.navigation(hub.settings)
        showing = bool(state["hidden"] or state["removed"])
        title.Visibility = tabs.Visibility = Visibility.Visible if showing else Visibility.Collapsed
        if showing:
            hidden()
            removed()

    page.refresh_sidebar_recovery = refresh
    refresh()
