MRV32: A Custom RV32 Computer System and Experimental Operating System

The MRV32 Platform is a complete, synthesizable RV32 computer system implemented in Verilog HDL, C, and 32-bit RISC-V assembly. It includes a custom RV32IM processor, external PSRAM memory, UART connectivity, SPI-based SD card storage, interrupt and trap handling, and a minimal operating system with a system calls and file descriptors-based kernel, a scheduler for multitasking, a shell, and user programs. The system has been implemented and tested on the Digilent Basys 3 FPGA.
	
	MRV32 was conceived in the spirit of autodidactic learning, experimentation, and education for those interested in computer hardware design. It is an attempt at creating a whole, working system that runs (ported) third party software, implementing the RV32IM ISA. Rather than starting with a CPU and building software around it, the goal has been to design an integrated system, including the processor, memory, storage, and peripherals from the ground up. It is inspired by Ben Eater's Youtube Channel, David Marion (AKA FPGA Dude), digital ham radio, and "Digital Computer Electronics" by Albert Paul Malvino and Jerald Brown.


PLATFORM HARDWARE OVERVIEW

	The MRV32 hardware can be described as centrally controlled with a point-to-point datapath and CSR directed device bus with minimal MMIO. Most of the control signals branch out from the centralized control module, with the remainder coming from the trap unit, which manages the direction to trap vectors in the event of syscalls and reception and scheduler interrupts. Please see the following Architecture sections for a more detailed description of the hardware and software architecture.
	
HOW TO CLONE THE REPO

Currently, MRV32 can only be built on Linux. For Windows, please use WSL to emulate the Linux environment.

	Install git
	-----------
	Depending on your Linux distro, type in the name of the appropriate package manager, install git, and press enter in the terminal.
	For example (Ubuntu): sudo apt install git
		    (Fedora): sudo dnf install git
	
	Cloning the repo
	----------------
	1) Go to the Github repository in your browser
	2) Click the green Code button
	3) Copy the web URL
	4) Open a terminal, and cd to the directory where you would like to put the code
	5) type "git clone <repo URL>" and press enter
	
HOW TO BUILD THE PLATFORM (WITH INCLUDED OS AND USER PROGRAMS)

	Vivado will need to be installed. It can be downloaded from the AMD website. The version that is known to be good is 2025.2. The tar archive installation may be necessary.
	Though the MRV32 Platform was designed for use on the Basys 3 FPGA in conjuction with the Digilent SD Card pmod and Mikroe DRAM click board (8 MB), it can probably be built for other FPGAs too. That said, these instructions will assume that the Basys 3 is being used with Vivado.
	First, extract the .tar file for the SOC. Open Vivado, and create a new project. In the project creation process, include the Verilog files and the constraints file (.xdc). Once the project is created, go to the IP catalog in Vivado and select the Clocking Wizard IP. Set up the clocking wizard to a clock speed of 80 MHz and to have one input port and one output port. The Clocking Wizard instantiation is already present in the top module. Generate the bitstream, and move on to setting up the physical fpga and micro SD card reader and RAM pcb.
	Next, connect the micro SD card reader to the fpga's JB PMOD port and put the RAM pcb on a breadboard so that both sides of it can be wired to the fpga's JA PMOD port (please refer to the Basys 3 datasheet for identifying the PMOD ports). When wiring the RAM board to the PMOD, refer to the Basys 3 datasheet and the constraints file for matching pcb pins to PMOD pins. Use short, uniformly lengthed wires to connect the RAM. It is recommended to run the PSRAM in SPI mode, until a good wiring scheme is achieved. This is done by setting the Basys 3's switch 7 (the eighth switch from the right) to the up position. 
	Once the physical board and peripherals are set up, it will be necessary to compile the OS. To do this, extract the OS .tar file and run the included compile.sh bash script in the command line by navigating to the correct directory and using the command:
	
		./compile.sh
		
This will create a file called "kernel.bin". Once the .bin file has been created, connect your micro SD card to the host computer, and from the same directory, run the command:

		lsblk
		
This will show you all of the drives on your computer. Identify your micro SD card. Once you know which drive your micro SD card is, use the following command to write the kernel image to the micro SD card:

		sudo dd if=kernel.bin of=/dev/sdb bs=512 seek=2000 conv=notrunc,fsync status=progress
		
In this example, "sdb" is the name of the micro SD card. It needs to be specified in the "of=/dev/sdx" portion of the command. Once the micro SD card is programmed, insert it into the micro SD card slot that is connected to the fpga.
	A serial terminal program will be necessary. Either Picocom or Putty is recommended. Picocom is recommended for uploading files. Once it is installed, you can run the Picocom.sh bash script to start Picocom with the appropriate baud rate (230400) and the upload script (send.py).
	Once the OS is compiled and the hardware is set up, it will be time to program the fpga. Connect the fpga to the host computer, turn it on, start the terminal program, and program the fpga with Vivado. You should see the prompt appear.
	
HOW TO RUN THE OS

	Once you see the prompt, use Picocom to upload user programs and files to the computer with the "receive_file" command. When you type in the command, it will ask you what you want to name the file. Type in the name, and press enter. At that point, press ctrl-A and then ctrl-X to bring up a prompt to enter the path of the file that you want to upload. Type in (or copy and paste) the file's path and press enter. You should see the upload process initiate, and ">"s being written to the terminal.
	There are two ported user programs included in the repository, rvcc (a C compiler) and kilo (a text editor). You can use the text editor to write programs on MRV32, and you can compile them with rvcc. The compiler's output file can be run as an executable in MRV32.
	Different user programs will have different heap size requirements. For the provided version of rvcc, a 2.5 MB heap will be adequate. kilo can be run with 10 KB. The current heap size can be adjusted before running the program by using the "config" command. After that, type in "prog_heap_size," and you will be prompted to enter the program heap size in bytes. Adjust this right before using the particular program. Other config options are "quantum" and "sched_tog," which adjust the quantum (time between scheduler interrupts) and scheduler activation, respectively.
	It is possible to run user programs in the background by typing an " &" after the command at the prompt.
	It is also possible to write programs (or download and port them) for MRV32 on the host machine and upload and run them. In order to do this, it will be necessary to make them position independent. Refer to the file "syscalls.h" for possible syscalls in MRV32 for writing your own user programs.
	
SUPPORTED AND TESTED DEVELOPMENT TOOLS

	So far, the only tested synthesis tool for the MRV32 Platform is Vivado. The reader is encouraged to try modifying and synthesizing the platform on other tools and letting the author know whether they work.
	Vivado xsim can be used to simulate the platform on the host computer. Though Icarus Verilog was recommended for version 1, it will be impractically slow for version 2.
	
	
A PATH TO DESIGNING YOUR OWN COMPUTER SYSTEM

	Designing a computer system can be a fun and rewarding challenge. The author feels that it is definitely within reach of most people that are willing to learn and have genuine interest in computers and how they work. There are really only two ingredients to getting started: knowing how the systems work and being able to code them. Here, a path will be presented to those interested in taking it on.
	The SAP (simple as possible) computers, presented in the book "Digital Computer Electronics" by Albert Malvino and Jerald Brown, are a good first step to learning about how computer processors and their surrounding systems work. These computers have a limited number of modules and relatively straight forward operation. SAP 1 can even be built on breadboards and programmed with switches. The book is written so that it is possible to understand the SAP computers without much extra reading. Buying a hard copy is encouraged.
	While learning the SAP computers, it is encouraged to start trying to code them in Verilog and simulate them. It won't be easy at first. Though Verilog's similarity to C makes it relatively intuitive, there will be obstacles in the beginning. It would be good to look up and work through some online tutorials first. Start simple and work your way up. Get a Verilog handbook. "Verilog HDL: A Guide to Digital Design and Synthesis" by Samir Palnitkar is a good one.
	The next level of coding in Verilog is synthesizability. Getting a Basys 3 or similar entry level FPGA and trying to run your Verilog on it is really the final hurdle to designing computers, and it is very satisfying. Getting the FPGA to cooperate can be a frustration, but it's a major victory when you succeed, and it really feels good. Also, once you know what works and what doesn't, the hardware bugs get fewer and farther between.
	

NOTES AND ACKNOWLEDGEMENTS

	The hardware system, OS, and user program source files have been included. With these files, the user should be able to simulate the system as is with the OS, modify either the hardware or the software, or add new or different user programs. It is hoped that the author's journey in producing this work will spark interest in FPGA work and OS development.
	The author was not the sole contributor to the porting of kilo. The user programs' licenses are included in the repository.
	The MIT license applies to both the platform's OS and hardware.
