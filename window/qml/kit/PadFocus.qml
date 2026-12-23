import QtQuick

// Where the controller is. Every button says it can be reached (padStop); this
// finds the one nearest in the direction pressed, inside whichever layer is on
// top (`scope`), and draws a ring around it. A part that moves about inside
// itself (the covers) takes the direction first, with padMove.
Item {
    id: root
    property Item scope: parent
    property Item target: null
    property bool shown: false // the ring is for a controller; the mouse hides it

    onTargetChanged: {
        if (root.previous) root.previous.padHere = false;
        root.previous = target;
        mark();
    }
    onShownChanged: mark()
    property Item previous: null
    function mark() { if (target) target.padHere = shown; }

    function collect(item, out) {
        if (!item || !item.visible || !item.enabled || item.opacity < 0.05) return out;
        if (item.padStop === true) {
            if (item.width > 0 && item.height > 0) out.push(item);
            return out;
        }
        for (let i = 0; i < item.children.length; i++) collect(item.children[i], out);
        return out;
    }
    function box(item) {
        const at = item.mapToItem(root, 0, 0);
        return { x: at.x, y: at.y, w: item.width, h: item.height };
    }
    // where the controller is inside it: a part with many places says which one
    function spot(item) { return box(item.padSpot?.() ?? item); }
    // the sidebar and the page are areas: only left and right cross between them
    function area(item) {
        for (let p = item; p; p = p.parent) if (p.padArea === true) return p;
        return null;
    }
    function here() { return !!target && collect(scope, []).indexOf(target) >= 0; }
    function go(item) {
        if (!item) return;
        target = item;
        reveal(item);
    }
    // Put the controller somewhere sensible if where it was has gone.
    function settle(preferred) {
        if (!here()) go(preferred && collect(scope, []).indexOf(preferred) >= 0 ? preferred : collect(scope, [])[0]);
    }

    function move(way, preferred) {
        const first = !shown;
        shown = true;
        const all = collect(scope, []);
        if (all.indexOf(target) < 0) { settle(preferred); return; }
        if (target.padMove && target.padMove(way)) return;
        if (first && target.padMove === undefined) return; // the first press only shows where you are
        const from = spot(target);
        const side = way === "left" || way === "right";
        let best = null, score = 1e9;
        for (const item of all) {
            if (item === target) continue;
            const to = spot(item);
            const ahead = way === "left" ? (from.x + from.w / 2) - (to.x + to.w / 2)
                        : way === "right" ? (to.x + to.w / 2) - (from.x + from.w / 2)
                        : way === "up" ? (from.y + from.h / 2) - (to.y + to.h / 2)
                        : (to.y + to.h / 2) - (from.y + from.h / 2);
            if (ahead <= 2) continue;
            const edge = way === "left" ? from.x - (to.x + to.w) : way === "right" ? to.x - (from.x + from.w)
                       : way === "up" ? from.y - (to.y + to.h) : to.y - (from.y + from.h);
            const gap = side ? Math.max(0, to.y - (from.y + from.h), from.y - (to.y + to.h))
                             : Math.max(0, to.x - (from.x + from.w), from.x - (to.x + to.w));
            const off = side ? Math.abs((from.y + from.h / 2) - (to.y + to.h / 2))
                             : Math.abs((from.x + from.w / 2) - (to.x + to.w / 2));
            // up and down stay in the area; left and right stay in the row, unless
            // they cross to the other area
            const across = area(item) !== area(target);
            if (side ? !across && gap > 0 : across) continue;
            // what lies straight that way wins over anything off to a side, so that
            // going down a column stays in it
            const found = (gap > 0 ? 10000 : 0) + Math.max(0, edge) + gap * 4 + off * 0.3;
            if (found < score) { best = item; score = found; }
        }
        go(best);
    }
    function press() {
        const first = !shown;
        shown = true;
        if (!here()) { settle(null); return; }
        if (first && target.padMove === undefined) return;
        if (target.padPress) target.padPress();
    }
    function release() { if (target && target.padRelease) target.padRelease(); }

    // scroll whatever the button is inside, so that it can be seen
    function reveal(item) {
        for (let p = item.parent; p; p = p.parent) {
            if (p.contentY === undefined || p.contentHeight === undefined || p.originY === undefined) continue;
            const at = item.mapToItem(p.contentItem, 0, 0).y;
            const end = p.originY + Math.max(0, p.contentHeight - p.height);
            if (at < p.contentY + 8) p.contentY = Math.max(p.originY, at - 8);
            else if (at + item.height > p.contentY + p.height - 8)
                p.contentY = Math.min(end, at + item.height - p.height + 8);
        }
    }

    Rectangle {
        id: ring
        visible: root.shown && !!root.target && !root.target.ownRing
        color: "transparent"
        border { width: 2; color: Appearance.colors.colPrimary }
        radius: Math.min(height / 2, ((root.target?.buttonRadius ?? Appearance.rounding.small) + 3))
        FrameAnimation {
            running: ring.visible
            onTriggered: {
                if (!root.target) return;
                const at = root.box(root.target);
                ring.x = at.x - 3;
                ring.y = at.y - 3;
                ring.width = at.w + 6;
                ring.height = at.h + 6;
            }
        }
    }
}
