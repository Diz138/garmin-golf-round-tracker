import Toybox.Graphics;
import Toybox.Lang;
import Toybox.System;
import Toybox.Test;
import Toybox.WatchUi;

(:test)
function everyScreenDrawsWithoutCrashing(logger as Logger) as Boolean {
    var settings = System.getDeviceSettings();
    var bitmap = Graphics.createBufferedBitmap({
        :width => settings.screenWidth,
        :height => settings.screenHeight
    }).get() as BufferedBitmap;
    var dc = bitmap.getDc();

    var model = getApp().model;
    model.selectCourse("Pine Meadows");
    model.confirmHoleSelection();

    var tracker = new golf_round_trackerView();
    tracker.onLayout(dc);
    var views = [
        new golf_round_courseSelectView(),
        new golf_round_holeSelectView(),
        tracker,
        new golf_round_confirmResetView(),
        new golf_round_endView(),
        new golf_round_saveRoundView()
    ] as Array<View>;
    for (var i = 0; i < views.size(); i++) {
        views[i].onUpdate(dc);
    }
    model.reset();
    return true;
}
