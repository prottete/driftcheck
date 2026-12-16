# Driftcheck

**What changed in the robot project folder since the last calibration?** Take a local SHA-256 inventory and compare it with the files on disk. Driftcheck reports edits, additions, deletions and possible moves. It never uploads file contents.

## Run the example

Use Python 3.12 or later. No dependencies are required.

```sh
python demo.py
```

The demo creates a temporary robot folder, changes one calibration value, renames a note and swaps a log for a data file. It cleans up its own example afterwards.

```text
Recorded 3 files
        changed  'calibration.csv'
          added  'run.csv'
        removed  'old.log'
 possible_moves  'notes.txt' -> 'todo.txt'
4 differences
```

## Check a real folder

Run these commands from the parent of a folder named `robot`. Keep the baseline in a trusted location outside the folder.

```sh
python driftcheck.py snapshot robot before.snapshot.json
python driftcheck.py check robot before.snapshot.json
python driftcheck.py check robot before.snapshot.json --json
```

Exit code **0** means success with no differences, **1** indicates drift and **2** indicates an error. Snapshot creation refuses to overwrite a file. The JSON baseline contains relative filenames and hashes and can reveal private information. Keep it out of public repositories.

## Design decisions

- Each check hashes regular files from scratch. This detects edits even when the size stays constant.
- Hidden files are included. Links inside the directory, special files and empty directories are skipped.
- Only one removed path and one added path with matching content qualify as a possible move. Ambiguous duplicates stay separate.
- File read errors stop the check. A size, identity or modification-time change during hashing also fails the run.

## Limits

A baseline is unsigned. Someone who can rewrite both the folder and baseline can hide changes. Use a trusted copy and a quiet directory. Concurrent changes can escape detection, including races involving links. This tool does not monitor permissions, identify malware or explain who changed a file.

Run `python -m unittest -v` for the test suite.
