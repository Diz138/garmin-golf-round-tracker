import Toybox.ActivityRecording;
import Toybox.Lang;
import Toybox.Test;

class FakeSession extends ActivityRecording.Session {
    var laps as Number = 0;
    var discarded as Boolean = false;

    function initialize() {
        Session.initialize();
    }

    function addLap() as Boolean {
        laps++;
        return true;
    }

    function stop() as Boolean {
        return true;
    }

    function discard() as Boolean {
        discarded = true;
        return true;
    }
}

module RoundFixture {
    // Pine Meadows: front nine is par 35, all 18 are par 70.
    function start(holeSelection as Number) as RoundModel {
        var model = new RoundModel();
        model.selectCourse("Pine Meadows");
        model.holeSelection = holeSelection;
        model.confirmHoleSelection();
        return model;
    }

    function startWithFake(fake as FakeSession) as RoundModel {
        var model = start(0);
        var real = model.session;
        if (real != null) {
            real.discard();
        }
        model.session = fake;
        // These belong to the discarded session and reject writes.
        model.holeField = null;
        model.strokesField = null;
        model.parField = null;
        return model;
    }

    function confirmHoles(model as RoundModel, count as Number) as Boolean {
        var finished = false;
        for (var i = 0; i < count; i++) {
            finished = model.confirmHole();
        }
        return finished;
    }
}

(:test)
function nineHolesScoresTheFrontNine(logger as Logger) as Boolean {
    var model = RoundFixture.start(0);
    model.incrementStroke();
    Test.assert(!RoundFixture.confirmHoles(model, 8));
    Test.assert(model.confirmHole());
    Test.assertEqual(model.totalStrokes, 36);
    Test.assertEqual(model.getScoreToPar(), 1);
    model.reset();
    return true;
}

(:test)
function eighteenHolesScoresTheFullCourse(logger as Logger) as Boolean {
    var model = RoundFixture.start(1);
    model.decrementStroke();
    model.decrementStroke();
    Test.assert(RoundFixture.confirmHoles(model, 18));
    Test.assertEqual(model.totalStrokes, 68);
    Test.assertEqual(model.getScoreToPar(), -2);
    model.reset();
    return true;
}

(:test)
function correctingAnEarlierHoleChangesTheTotal(logger as Logger) as Boolean {
    var model = RoundFixture.start(0);
    RoundFixture.confirmHoles(model, 2);
    Test.assert(model.previousHole());
    Test.assertEqual(model.counter, 5);
    model.incrementStroke();
    Test.assert(RoundFixture.confirmHoles(model, 8));
    Test.assertEqual(model.totalStrokes, 36);
    model.reset();
    return true;
}

(:test)
function strokesNeverGoBelowZero(logger as Logger) as Boolean {
    var model = RoundFixture.start(0);
    for (var i = 0; i < 10; i++) {
        model.decrementStroke();
    }
    Test.assertEqual(model.counter, 0);
    model.reset();
    return true;
}

(:test)
function recordingRunsFromFirstHoleToLast(logger as Logger) as Boolean {
    var model = RoundFixture.start(0);
    var session = model.session;
    if (session == null) {
        logger.error("no recording session was created");
        return false;
    }
    Test.assert(session.isRecording());
    RoundFixture.confirmHoles(model, 9);
    Test.assert(!session.isRecording());
    model.reset();
    return true;
}

(:test)
function everyHoleRecordsALap(logger as Logger) as Boolean {
    var session = new FakeSession();
    RoundFixture.confirmHoles(RoundFixture.startWithFake(session), 9);
    Test.assertEqual(session.laps, 9);
    return true;
}

(:test)
function resetDiscardsTheRecording(logger as Logger) as Boolean {
    var session = new FakeSession();
    var model = RoundFixture.startWithFake(session);
    model.reset();
    Test.assert(session.discarded);
    Test.assert(model.session == null);
    return true;
}

// Fails today: reconfirming a hole records it twice. Fixed in phase 3.
(:test)
function knownBugCorrectingAHoleRecordsOneLap(logger as Logger) as Boolean {
    var session = new FakeSession();
    var model = RoundFixture.startWithFake(session);
    model.confirmHole();
    model.previousHole();
    model.confirmHole();
    logger.debug("laps for hole 1: " + session.laps);
    return session.laps == 1;
}
