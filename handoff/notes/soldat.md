# Soldat (`soldat`)
Status: setup and server checked by hand, PlayHub run in the test queue.
- LinuxGSM `sol`, app 638500 (anonymous), Soldat 1.7.1, 57 MB, about 27 MB of memory. 32 bit.
- One UDP port. The server also opens TCP game port + 10 to send maps to players. PlayHub can't publish a port that depends on another, so Allow_Download is 0 and the note says so.
- Remote admin uses TCP on the game port. PlayHub only publishes UDP there, so it can't be reached from outside. The admin password still works in the game (/adminlog).
- Real start with bots in Capture the Flag, Team Deathmatch and Infiltration: they fight, the port is right, stops on SIGTERM. Deathmatch started, no kill seen in 20 seconds.
- Setup run twice gives the same file; going back to the defaults puts everything back.
- The server prints "Assertion Failed" lines from Steam at the start. They do no harm.
