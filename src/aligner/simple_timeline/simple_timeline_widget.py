# ui/timeline/simple_timeline.py
import numpy as np
import pyqtgraph as pg
from PySide6.QtWidgets import QVBoxLayout, QWidget

from aligner.simple_timeline.timeline import Timeline
from aligner.tracks.timebase import TrackTimeBase
from aligner.ui.style.theme import Theme, factor_color_brightness, qcolor_to_tuple


class SimpleTimelineWidget(QWidget):
    def __init__(self, timeline: Timeline, theme: Theme):
        """main class for the visualization of the timelines."""
        super().__init__()
        self.timeline: Timeline = timeline
        self.theme: Theme = theme

        self.left_intensity: np.ndarray | None = None
        self.right_intensity: np.ndarray | None = None
        self.on_intensity_changed = None  # optional callback

        layout: QVBoxLayout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        # ruler
        # self.ruler: RulerWidget = RulerWidget(timeline)
        # layout.addWidget(self.ruler)

        # left plot
        self.left_plot: pg.PlotWidget = pg.PlotWidget()
        self.left_plot.setYRange(0, 1)
        self.left_plot.setLimits(yMin=0, yMax=1)
        self.left_plot.disableAutoRange(axis="y")
        self.left_curve = self.left_plot.plot([], pen="c")
        self.left_plot.setMouseEnabled(x=True, y=False)
        layout.addWidget(self.left_plot)

        # right plot
        self.right_plot: pg.PlotWidget = pg.PlotWidget()
        self.right_plot.setYRange(0, 1)
        self.right_plot.setYRange(0, 1)
        self.right_plot.setLimits(yMin=0, yMax=1)
        self.right_plot.disableAutoRange(axis="y")
        self.right_curve = self.right_plot.plot([], pen="m")
        self.right_plot.setXLink(self.left_plot)
        self.right_plot.setMouseEnabled(x=True, y=False)
        layout.addWidget(self.right_plot)

        # playhead
        self.playhead_left: pg.InfiniteLine = pg.InfiniteLine(
            angle=90, movable=False, pen="y"
        )
        self.playhead_right: pg.InfiniteLine = pg.InfiniteLine(
            angle=90, movable=False, pen="y"
        )
        self.left_plot.addItem(self.playhead_left)
        self.right_plot.addItem(self.playhead_right)
        # left label
        self.playhead_label_left = pg.TextItem("", anchor=(0, 1))
        self.playhead_label_left.setColor("y")
        self.left_plot.addItem(self.playhead_label_left)
        # right label
        self.playhead_label_right = pg.TextItem("", anchor=(0, 1))
        self.playhead_label_right.setColor("y")
        self.right_plot.addItem(self.playhead_label_right)
        # start and end line
        self.start_line_left = pg.InfiniteLine(angle=90, movable=False, pen="g")
        self.start_line_right = pg.InfiniteLine(angle=90, movable=False, pen="g")
        self.end_line_left = pg.InfiniteLine(angle=90, movable=False, pen="r")
        self.end_line_right = pg.InfiniteLine(angle=90, movable=False, pen="r")
        self.left_plot.addItem(self.start_line_left)
        self.left_plot.addItem(self.end_line_left)
        self.right_plot.addItem(self.start_line_right)
        self.right_plot.addItem(self.end_line_right)

        # connect timeline callbacks
        timeline.on_playhead_changed = self.update_playhead
        timeline.on_tracks_changed = self.update_curves
        timeline.on_selected_track_changed = self.update_highlight
        timeline.on_bounds_changed = self.update_start_end_bounds

    def _update_label_for_side(self, timebase, label, t):
        if not timebase:
            label.setText("")
            return
        track = timebase.get_current_derived_track()
        if not track:
            label.setText("")
            return

        sr = track.get_sample_rate()
        total_frames = int(timebase.duration * sr)
        track_frame = int((t - timebase.offset) * sr)
        text = f"{t:6.3f}s | {track_frame}/{total_frames}"
        label.setText(text)
        label.setPos(t, 0.55)

    def update_playhead(self, frame: int):
        """update play-head position and display the intensity."""
        t = frame / self.timeline.visualization_fps
        self.playhead_left.setPos(t)
        self.playhead_right.setPos(t)
        self._update_label_for_side(self.timeline.left, self.playhead_label_left, t)
        self._update_label_for_side(self.timeline.right, self.playhead_label_right, t)
        # # update label.
        # timebase = (
        #     self.timeline.get_selected_timebase()
        #     or self.timeline.left
        #     or self.timeline.right
        # )
        # if timebase:
        #     track = timebase.get_current_derived_track()
        #     if track:
        #         sr = track.get_sample_rate()
        #         total_frames = int(timebase.duration * sr)
        #         track_frame = int(t * sr)
        #         text = f"{t:6.3f}s | {track_frame}/{total_frames}"
        #         # left
        #         self.playhead_label_left.setText(text)
        #         self.playhead_label_left.setPos(t, 0.6)

        #         # right
        #         self.playhead_label_right.setText(text)
        #         self.playhead_label_right.setPos(t, 0.6)

        # update on intensity.
        if self.on_intensity_changed:
            if self.timeline.left:
                track_frame = frame - int(
                    self.timeline.left.offset * self.timeline.visualization_fps
                )
                li = self._sample(self.left_intensity, track_frame)
            else:
                li = None
            if self.timeline.right:
                track_frame = frame - int(
                    self.timeline.right.offset * self.timeline.visualization_fps
                )
                ri = self._sample(self.right_intensity, track_frame)
            else:
                ri = None
            self.on_intensity_changed(li, ri)

    def _sample(self, curve: np.ndarray | None, frame: int):
        """just get the intensity of the currently active curves."""
        if curve is None or len(curve) == 0:
            return None
        idx = max(0, min(frame, len(curve) - 1))
        return float(curve[idx])

    def update_start_end_bounds(self):
        start = self.timeline.start_frame / self.timeline.visualization_fps
        end = self.timeline.end_frame / self.timeline.visualization_fps
        self.start_line_left.setPos(start)
        self.end_line_left.setPos(end)

        self.start_line_right.setPos(start)
        self.end_line_right.setPos(end)

    def update_curves(self):
        """
        rebuild left/right curves from the current tracks
        """
        # left.
        if self.timeline.left is not None:
            timebase: TrackTimeBase = self.timeline.left
            track = timebase.get_current_derived_track()

            # color.
            line_color = self.theme.clip_fill_left
            fill_color = factor_color_brightness(line_color, 1.0)
            brush = qcolor_to_tuple(fill_color)

            if track and track.intensity_curve is not None:
                curve = track.intensity_curve
                sr = track.get_sample_rate()
                offset = timebase.offset

                # base line at 0.5
                duration = timebase.duration
                x_base = np.array(
                    [0 + offset, duration / 2 + offset, duration + offset]
                )
                y_base = np.array([0.5, 0.5, 0.5])
                self.left_curve.setData(x_base, y_base, fillLevel=0, brush=brush)

                # overlay only where curve is non-zero
                idx = np.nonzero(curve)[0]
                if len(idx) > 0:
                    x = idx / sr + offset
                    y = curve[idx]
                    self.left_curve.setData(x, y, pen="y")

                # x = np.arange(len(track.intensity_curve)) /  track.get_sample_rate()
                # x = x + timebase.offset
                # self.left_curve.setData(x, track.intensity_curve, fillLevel=0, brush=brush)
                # self.left_intensity = track.intensity_curve
            else:
                duration = timebase.duration
                x = np.array(
                    [
                        0 + timebase.offset,
                        (duration / 2) + timebase.offset,
                        duration + timebase.offset,
                    ]
                )
                y = np.array([0.5, 0.5, 0.5])
                assert len(x) == len(y), f"Shape mismatch: x={len(x)}, y={len(y)}"
                self.left_curve.setData(x, y, fillLevel=0, brush=brush)
                self.left_intensity = None

        else:
            self.left_curve.setData([], [])
            self.left_intensity = None

        # right.
        if self.timeline.right is not None:
            timebase: TrackTimeBase = self.timeline.right
            track = timebase.get_current_derived_track()

            # color.
            line_color = self.theme.clip_fill_right
            fill_color = factor_color_brightness(line_color, 1.0)
            brush = qcolor_to_tuple(fill_color)

            if track and track.intensity_curve is not None:
                curve = track.intensity_curve
                sr = track.get_sample_rate()
                offset = timebase.offset

                # base line at 0.5
                duration = timebase.duration
                x_base = np.array(
                    [0 + offset, duration / 2 + offset, duration + offset]
                )
                y_base = np.array([0.5, 0.5, 0.5])
                self.right_curve.setData(x_base, y_base, fillLevel=0, brush=brush)

                # overlay only where curve is non-zero
                idx = np.nonzero(curve)[0]
                if len(idx) > 0:
                    x = idx / sr + offset
                    y = curve[idx]
                    self.right_curve.setData(x, y, pen="y")
                # x = np.arange(len(track.intensity_curve)) /  track.get_sample_rate()
                # x = x + timebase.offset
                # self.right_curve.setData(x, track.intensity_curve, fillLevel=0, brush=brush)
                # self.right_intensity = track.intensity_curve
            else:
                duration = timebase.duration
                x = np.array(
                    [
                        0 + timebase.offset,
                        (duration / 2) + timebase.offset,
                        duration + timebase.offset,
                    ]
                )
                y = np.array([0.5, 0.5, 0.5])
                assert len(x) == len(y), f"Shape mismatch: x={len(x)}, y={len(y)}"
                self.right_curve.setData(x, y, fillLevel=0, brush=brush)
                self.right_intensity = None
        else:
            self.right_curve.setData([], [])
            self.right_intensity = None

        # update the timeline range.
        max_duration = max(
            (tb.duration for tb in [self.timeline.left, self.timeline.right] if tb),
            default=0.0,
        )
        self.left_plot.setXRange(0, max_duration, padding=0)
        self.right_plot.setXRange(0, max_duration, padding=0)
        # self.left_plot.setLabel('bottom', 'Time (s)')
        # self.left_plot.setLabel('top', 'Frame')
        # self.right_plot.setLabel('bottom', 'Time (s)')
        # self.right_plot.setLabel('top', 'Frame')

        # remove it from here!
        self.update_start_end_bounds()

        self.update_highlight(self.timeline.get_selected_timebase())

    def update_highlight(self, selected: TrackTimeBase | None):
        # left.
        if self.timeline.left is not None:
            timebase = self.timeline.left
            if timebase is selected:
                line = self.theme.clip_fill_left_selected
            else:
                line = factor_color_brightness(self.theme.clip_fill_left, 0.40)

            fill = factor_color_brightness(line, 1.0)
            brush = qcolor_to_tuple(fill)

            self.left_curve.setPen(pg.mkPen(line, width=2))
            self.left_curve.setBrush(brush)

        # right.
        if self.timeline.right is not None:
            timebase = self.timeline.right
            if timebase is selected:
                line = self.theme.clip_fill_right_selected
            else:
                line = factor_color_brightness(self.theme.clip_fill_right, 0.40)

            fill = factor_color_brightness(line, 1.0)
            brush = qcolor_to_tuple(fill)

            self.right_curve.setPen(pg.mkPen(line, width=2))
            self.right_curve.setBrush(brush)
