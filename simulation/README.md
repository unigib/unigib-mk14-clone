# Simulation exports

## PIC16F877 in SimulIDE 1.1.0-SR2

The manually built [mk14.sim1](mk14.sim1) uses a PIC16F877. The
[p16F877.mcu](simulide/p16F877.mcu) file contains the EEPROM peripheral
configuration needed by the supplied firmware. SimulIDE's `pics.xml` already
points to that model; it does not need changing.

To use the model on another machine:

1. Close SimulIDE 1.1.0-SR2.
2. In its installation directory, back up `data/PIC/p16F877.mcu`, then replace
   it with the repository's `simulation/simulide/p16F877.mcu`. This changes the
   PIC16F877 model for all circuits using that installation. Do not overwrite
   a model from a different SimulIDE version without checking compatibility.
3. Start SimulIDE and open [mk14.sim1](mk14.sim1). If the initial EEPROM data
   is missing, right-click the PIC, select **Load EEPROM data from file**, and
   load [pic14-initial-eeprom.data](pic14-initial-eeprom.data). This replaces
   the simulated EEPROM contents. Press and release the A5 reset button after
   starting the simulation.

Reinstalling or updating SimulIDE may replace the modified model, so repeat
the installation step if needed. The installed application itself is not
required to use the repository copy.

## Converting the KiCad schematic

1. Run [export-netlists.bat](export-netlists.bat) to export the current KiCad
   schematic. The generated `.net` and `.cir` files are ignored by Git.
2. From PowerShell, run `.\simulation\convert-to-simulide.bat`. Python 3 is
   required. Read the warnings printed for unsupported components and pins.
3. Open `unigib-mk14-clone-wired.sim1` in a SimulIDE build that supports the
   PIC16F877. Older drafts generated before the loader-format fix may appear
   blank; regenerate under a new name, for example:

   ```powershell
   python .\simulation\kicad_to_simulide.py -o .\simulation\new-wired.sim1
   ```

The converter does not overwrite an existing output file: rename or move the
previous draft before running it again. The original
`unigib-mk14-clone.sim1` is not overwritten.

## Important limitations

This is an **incomplete draft**, not a working simulation. SimulIDE tunnels
with matching `KICAD_NET_<code>` names connect supported pins on the same
KiCad net. These are electrical connections even though no long wires are
drawn between components. The converter reports omitted parts and pins,
including the 5082-7441 display, regulator, power switch, connectors and PIC
supply/oscillator pins. Add and verify them before attempting simulation.
The imported `10-XX` pushbutton symbol internally joins pins 1/2 and 3/4;
the converter merges their net names accordingly and reports these joins.
Transistors and diodes use generic models, and the 20 MHz PIC model is not a
hardware-accurate simulation of the oscillator or power supply.

The PIC points to the local
[firmware HEX](../firmware/PIC14_280723/PIC14_280723.HEX); verify it loads in
SimulIDE. Conversion has not been validated by running the complete circuit.
SimulIDE 2.x uses `.sim2` and differs from 1.x; compatibility with imported
`.sim1` circuits and PIC support depend on the specific build.
