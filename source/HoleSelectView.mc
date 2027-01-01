import Toybox.Graphics;
import Toybox.WatchUi;

class golf_round_holeSelectView extends WatchUi.View {
    function initialize() {
        View.initialize();
    }

    function onUpdate(dc as Dc) as Void {
        var width = dc.getWidth();
        var height = dc.getHeight();
        var centerX = width / 2;
        var holeSelection = getApp().model.holeSelection;

        dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_BLACK);
        dc.clear();

        // Title
        dc.setColor(Graphics.COLOR_WHITE, Graphics.COLOR_TRANSPARENT);
        dc.drawText(
            centerX,
            height / 5,
            Graphics.FONT_MEDIUM,
            "Start Round",
            Graphics.TEXT_JUSTIFY_CENTER | Graphics.TEXT_JUSTIFY_VCENTER
        );

        // Divider line under title
        dc.setColor(Graphics.COLOR_DK_GRAY, Graphics.COLOR_TRANSPARENT);
        dc.drawLine(width / 4, height / 3, width * 3 / 4, height / 3);

        // 9 holes row
        var rowHeight = dc.getFontHeight(Graphics.FONT_SMALL);
        var nineY = height * 5 / 9;
        if (holeSelection == 0) {
            dc.setColor(Graphics.COLOR_LT_GRAY, Graphics.COLOR_LT_GRAY);
            dc.fillRectangle(0, nineY - rowHeight / 2, width, rowHeight);
            dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_TRANSPARENT);
        } else {
            dc.setColor(Graphics.COLOR_WHITE, Graphics.COLOR_TRANSPARENT);
        }
        dc.drawText(
            centerX,
            nineY,
            Graphics.FONT_SMALL,
            "9 Holes",
            Graphics.TEXT_JUSTIFY_CENTER | Graphics.TEXT_JUSTIFY_VCENTER
        );

        // 18 holes row
        var eighteenY = height * 7 / 9;
        if (holeSelection == 1) {
            dc.setColor(Graphics.COLOR_LT_GRAY, Graphics.COLOR_LT_GRAY);
            dc.fillRectangle(0, eighteenY - rowHeight / 2, width, rowHeight);
            dc.setColor(Graphics.COLOR_BLACK, Graphics.COLOR_TRANSPARENT);
        } else {
            dc.setColor(Graphics.COLOR_WHITE, Graphics.COLOR_TRANSPARENT);
        }
        dc.drawText(
            centerX,
            eighteenY,
            Graphics.FONT_SMALL,
            "18 Holes",
            Graphics.TEXT_JUSTIFY_CENTER | Graphics.TEXT_JUSTIFY_VCENTER
        );
    }
}
