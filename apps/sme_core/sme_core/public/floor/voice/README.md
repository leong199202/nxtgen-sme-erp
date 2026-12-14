# Voice lines

Each screen plays a short recorded line in the worker's language, if one exists.

1. Record the line (2 to 4 seconds, a native speaker, quiet room) as MP3.
2. Save it as `voice/<language>/<key>.mp3`, for example `voice/my/enter_pin.mp3`.
   Keys are the names in `i18n/en.json`. Languages: my, ne, bn, ms, en, zh.
3. List it in `index.json`, for example `{"my": ["enter_pin", "wrong_pin"]}`.
4. Run `bench build --app sme_core` (or restart the containers).

Lines the screens play today: who_are_you, enter_pin, wrong_pin, locked,
not_allowed, find_stock, point_camera, rack_not_found, rack_empty.
No AI is used: these are plain recordings.
