# Project CARS 2 (`project_cars_2`)
Status: CAN'T BE TESTED HERE. Steam app 413770 is refused for anonymous logins (checked), so it needs an account.
- Image ghcr.io/gameservermanagers/gameserver:pc2. The yaml comes from the tested project_cars one.
- Setting names are from the server's sample files and Lua scripts (LinuxGSM's sample config, and text files in a public copy of the server; the copied program itself was not run). Options that couldn't be confirmed there were left out: rolling start, pit stop, speed of time and weather.
- Car classes and tracks are text fields, as the server's own lists couldn't be read. The five default tracks are from a config somebody uses.
- Setup tested in the image. To test for real: an account, then look for "Verify setup" and "not valid" in the log.
