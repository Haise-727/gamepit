import QtQuick

// The ids of the games on show, changed one step at a time, so that a view
// moves its covers around instead of redrawing them all.
ListModel {
    id: root
    function sync(games) {
        const want = games.map(game => game.id);
        for (let i = root.count - 1; i >= 0; i--)
            if (!want.includes(root.get(i).gameId)) root.remove(i);
        want.forEach((id, place) => {
            let at = -1;
            for (let j = place; j < root.count; j++)
                if (root.get(j).gameId === id) { at = j; break; }
            if (at < 0) root.insert(place, { gameId: id });
            else if (at !== place) root.move(at, place, 1);
        });
    }
}
