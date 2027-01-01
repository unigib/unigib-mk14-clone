28th July 2023
This is the most recent update to Karen Ortons SC/MP emulation code.
The PIC14 is Karens PIC-based emulation of the Science of Cambridge Mk14
kit using a 20MHz PIC16F876 or PIC16F877.  'A' versions are ok too.
PCB gerbers are available for both versions.

My humble edits:
added save RAM after hexload (previously hexloaded programs were volatile on power-off)
added default Science of Cambridge message on a newly blown PIC.
fixed the DAE instruction which previously corrupted the SC/MP EX register
fixed PIC reset clearing SCIOS P1 (display pointer) and P2 (memory pointer) values

Sadly Karen is no longer with us but her projects continue to inspire.

Phil_G 28/07/23
http://philg.uk
philg@talk21.com

Discussion forum: 
https://www.vintage-radio.net/forum/forumdisplay.php?f=16




