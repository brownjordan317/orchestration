class Catalog:
    """Expand compound controls into separate demonstrations for each direction."""

    @staticmethod
    def recipe(left, right, motion, action, source=None):
        return {"Left": left, "Right": right, "Motion": motion, "Action": action, "Source": source}

    @classmethod
    def entries(cls, settings, mode):
        side = settings.side.currentText()
        def single(pose, motion, label, source=None):
            return cls.recipe(pose if side == "Left" else "", pose if side == "Right" else "",
                              motion, label, source)
        if mode == "mouse":
            move = settings.pointer["Move pointer"].currentText()
            for name, source in settings.pointer.items():
                if source.currentText() != "Disabled":
                    yield single(source.currentText(), "Lift" if name == "Reposition" else name, name, source)
            boxes = settings.actions
            for (group, name), box in boxes.items():
                value = box.currentText()
                if value == "Disabled" or group.endswith("wipes"):
                    continue
                pose = name.split()[-1].capitalize()+" pinch"
                if group == "Right hand":
                    yield cls.recipe("",pose,"Pinch",value,box)
                elif group == "Left hand":
                    yield cls.recipe(pose, "", "Pinch", value, box)
                    if value == "Media wheel":
                        for direction, track in (("left", "Previous track"), ("right", "Next track")):
                            yield cls.recipe(pose, "Two fingers", "Swipe "+direction, track, box)
                        for direction in ("up", "down"):
                            yield cls.recipe(pose, pose, "Right "+("higher" if direction == "up" else "lower"),
                                             "Volume "+direction, box)
                    elif value == "Left click" and side == "Right" and move != "Disabled":
                        yield cls.recipe(pose, move, "Move pointer", "Drag", box)
                elif value == "Scroll":
                    for direction in ("up", "down"):
                        yield cls.recipe(pose, pose, "Right "+("higher" if direction == "up" else "lower"),
                                         "Scroll "+direction, box)
                elif value == "Zoom and rotate":
                    for movement, action in (("Pull apart", "Zoom in"), ("Bring together", "Zoom out"),
                                             ("Turn clockwise", "Rotate right"), ("Turn counterclockwise", "Rotate left")):
                        yield cls.recipe(pose, pose, movement, action, box)
                else:
                    yield cls.recipe(pose, pose, "Pinch", value, box)
            swipes = {k: v for (group, k), v in boxes.items() if group.endswith("wipes")}
        else:
            swipes = settings.commands.boxes[mode]
        for name, box in sorted(swipes.items()):
            if box.currentText() != "Disabled":
                pose = {"2":"Two fingers", "3":"Three fingers", "4":"Four fingers"}[name[0]]
                yield single(pose, "Swipe "+name.split()[-1], box.currentText(), box)
