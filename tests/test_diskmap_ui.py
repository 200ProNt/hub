import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch


@unittest.skipUnless(sys.platform == "win32", "WPF requires Windows")
class DiskMapUITests(unittest.TestCase):
    def test_calculate_reveals_disk_map_clockwise_and_respects_motion_setting(self):
        from native.ui import ApartmentState, HubWindow, Page, Thread, ThreadStart
        from System import TimeSpan
        from System.Windows import Point, RoutedEventArgs, Visibility
        from System.Windows.Automation import AutomationProperties
        from System.Windows.Controls import Button, Canvas, WrapPanel
        from System.Windows.Media import RotateTransform
        from System.Windows.Threading import Dispatcher, DispatcherFrame, DispatcherTimer
        from tools import diskmap

        errors = []

        def wait(milliseconds):
            frame = DispatcherFrame()
            timer = DispatcherTimer()
            timer.Interval = TimeSpan.FromMilliseconds(milliseconds)

            def stop(*_):
                timer.Stop()
                frame.Continue = False

            timer.Tick += stop
            timer.Start()
            Dispatcher.PushFrame(frame)

        def check():
            try:
                with tempfile.TemporaryDirectory() as folder:
                    root = Path(folder)
                    for name, size in (("first", 600), ("second", 400)):
                        (root / name).mkdir()
                        (root / name / "file.bin").write_bytes(bytes(size))

                    def run_job(_page, route, payload, done, _progress, _cancel, finished):
                        self.assertEqual(route, "/api/diskmap/jobs")
                        finished()
                        done(diskmap.scan(payload["folder"]))

                    settings = {"hub-style": "glass", "hub-theme": "dark", "hub-motion": "off", "hub-language": "en"}
                    with patch("native.ui.preferences.read", return_value=settings), patch.object(Page, "run"), \
                            patch.object(Page, "run_job", autospec=True, side_effect=run_job):
                        hub = HubWindow(1, "test", str(root))
                        try:
                            window = hub.window
                            window.ShowActivated = False
                            window.ShowInTaskbar = False
                            window.Opacity = 0
                            window.Show()
                            hub.go("diskmap")
                            panel = hub.current.panel
                            button = next(control for row in panel.Children if isinstance(row, WrapPanel)
                                          for control in row.Children if AutomationProperties.GetName(control) == "Calculate sizes")
                            chart = next(control for control in panel.Children if isinstance(control, Canvas))
                            self.assertEqual(chart.Visibility, Visibility.Collapsed)

                            def calculate():
                                button.RaiseEvent(RoutedEventArgs(Button.ClickEvent))

                            with patch.object(hub, "motion_enabled", return_value=True):
                                calculate()
                                self.assertEqual(chart.Visibility, Visibility.Visible)
                                self.assertEqual(chart.Children.Count, 2)
                                clip = chart.Clip
                                first = clip.Geometry1.Geometry2.Transform
                                second = clip.Geometry2.Geometry2.Transform
                                for rotation in (first, second):
                                    rotation.BeginAnimation(RotateTransform.AngleProperty, None)

                                first.Angle = 90
                                self.assertTrue(clip.FillContains(Point(118, 34)))
                                self.assertFalse(clip.FillContains(Point(118, 118)))
                                self.assertFalse(clip.FillContains(Point(34, 34)))
                                first.Angle = 180
                                second.Angle = 270
                                self.assertTrue(clip.FillContains(Point(118, 118)))
                                self.assertTrue(clip.FillContains(Point(34, 118)))
                                self.assertFalse(clip.FillContains(Point(34, 34)))

                                calculate()
                                self.assertIsNotNone(chart.Clip)
                                wait(760)
                                self.assertIsNone(chart.Clip)

                            calculate()
                            self.assertIsNone(chart.Clip)
                            self.assertEqual(chart.Visibility, Visibility.Visible)
                            self.assertEqual(chart.Children.Count, 2)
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
