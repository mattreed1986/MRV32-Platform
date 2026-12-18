#!/usr/bin/env python3
"""
UART file sender.

Protocol (must match receive.c):
    1. Sender writes "<filesize>\n" as ASCII.
    2. For each chunk, receiver sends one 'K'; sender then writes that chunk.
       Chunks are CHUNK bytes except the last, which is filesize % CHUNK.
    3. Exactly one 'K' per chunk. No trailing ack after the final chunk.

Usage:
    ./send.py FILE                       # stdin/stdout are the port
    ./send.py FILE --port /dev/ttyUSB0
"""

import argparse
import os
import select
import sys
import termios
import time

CHUNK = 512

# --------------------------------------------------------------------------
# Serial line setup
# --------------------------------------------------------------------------

BAUD_MAP = {
    9600: termios.B9600,
    19200: termios.B19200,
    38400: termios.B38400,
    57600: termios.B57600,
    115200: termios.B115200,
    230400: getattr(termios, "B230400", None),
}


def make_raw(fd, baud=None):
    """Put fd into 8N1 raw mode. Returns the previous attributes."""
    old = termios.tcgetattr(fd)
    m = termios.tcgetattr(fd)

    # Input: no CR/NL translation, no break handling, no software flow control.
    m[0] &= ~(termios.IGNBRK | termios.BRKINT | termios.PARMRK |
              termios.ISTRIP | termios.INLCR | termios.IGNCR |
              termios.ICRNL | termios.IXON | termios.IXOFF | termios.IXANY)
    # Output: no post-processing (this is what would mangle 0x0A in the payload).
    m[1] &= ~termios.OPOST
    # Control: 8N1, no hardware flow control, ignore modem lines.
    m[2] &= ~(termios.CSIZE | termios.PARENB | termios.CSTOPB |
              termios.CRTSCTS)
    m[2] |= termios.CS8 | termios.CLOCAL | termios.CREAD
    # Local: no echo, no canonical mode, no signal chars.
    m[3] &= ~(termios.ECHO | termios.ECHOE | termios.ECHOK | termios.ECHONL |
              termios.ICANON | termios.ISIG | termios.IEXTEN)

    if baud is not None:
        m[4] = baud   # ispeed
        m[5] = baud   # ospeed

    m[6][termios.VMIN] = 1
    m[6][termios.VTIME] = 0

    termios.tcsetattr(fd, termios.TCSANOW, m)
    return old


# --------------------------------------------------------------------------
# I/O helpers
# --------------------------------------------------------------------------

def write_all(fd, data):
    """os.write can write short on a tty. Loop until it's all out."""
    sent = 0
    while sent < len(data):
        n = os.write(fd, data[sent:])
        if n <= 0:
            raise IOError("write returned %d with %d bytes left"
                          % (n, len(data) - sent))
        sent += n


def wait_ack(fd, timeout):
    """
    Read until 'K' arrives. Any other byte is target output; forward it to
    stderr. Returns True on ack, False on timeout.
    """
    end = time.time() + timeout
    while True:
        remaining = end - time.time()
        if remaining <= 0:
            return False
        r, _, _ = select.select([fd], [], [], remaining)
        if not r:
            return False
        b = os.read(fd, 1)
        if not b:
            return False          # EOF -- port closed
        if b == b'K':
            return True
        sys.stderr.write(b.decode('ascii', 'replace'))
        sys.stderr.flush()


# --------------------------------------------------------------------------
# Transfer
# --------------------------------------------------------------------------

def write_paced(fd, data, byte_delay):
    for b in data:
        write_all(fd, bytes([b]))
        if byte_delay:
            time.sleep(byte_delay)

def send(fdin, fdout, data, timeout, post_ack_delay, byte_delay, terminator):
    total = len(data)
    write_all(fdout, b"%d\n" % total)

    nchunks = (total + CHUNK - 1) // CHUNK
    sent = 0

    for i in range(nchunks):
        if not wait_ack(fdin, timeout):
            sys.stderr.write(
                "\nno ack for chunk %d/%d (offset %d, %d/%d bytes sent)\n"
                % (i + 1, nchunks, i * CHUNK, sent, total))
            return 1

        if post_ack_delay:
            time.sleep(post_ack_delay)

        piece = data[i * CHUNK:(i + 1) * CHUNK]
        write_paced(fdout, piece, byte_delay)
        sent += len(piece)

        sys.stderr.write(">")
        sys.stderr.flush()

    if terminator:
        # receive.c blocks on a final sys_read_raw() after the last chunk.
        # This unsticks it so sys_close() runs. Drop the flag if you remove
        # that read from the receiver.
        write_paced(fdout, terminator, byte_delay)

    sys.stderr.write("\nsent %d/%d bytes in %d chunks\n" % (sent, total, nchunks))
    return 0


def main():
    ap = argparse.ArgumentParser(description="Send a file over UART.")
    ap.add_argument("file")
    ap.add_argument("--port", help="serial device; default is stdin/stdout")
    ap.add_argument("--baud", type=int, default=230400,
                    help="set line speed; omit if another program owns the port")
    ap.add_argument("--timeout", type=float, default=20.0,
                    help="seconds to wait for each ack (default 10)")
    ap.add_argument("--post-ack-delay", type=float, default=0.005,
                    help="settle time after each ack (default 0)")
    ap.add_argument("--terminator", default="",
                    help="byte to send after the last chunk, e.g. 'K'")
    ap.add_argument("--no-raw", action="store_true",
                    help="skip termios setup (port already configured)")
    ap.add_argument("--byte-delay", type=float, default=0.0003, 
                    help="delay between payload bytes in seconds (default 0.002)")
    args = ap.parse_args()

    if args.baud is not None and BAUD_MAP.get(args.baud) is None:
        ap.error("unsupported baud rate: %s" % args.baud)
    baud = BAUD_MAP.get(args.baud) if args.baud else None

    with open(args.file, "rb") as f:
        data = f.read()

    opened = None
    if args.port:
        opened = os.open(args.port, os.O_RDWR | os.O_NOCTTY)
        fdin = fdout = opened
    else:
        fdin, fdout = sys.stdin.fileno(), sys.stdout.fileno()

    saved = {}
    try:
        if not args.no_raw:
            for fd in {fdin, fdout}:
                if os.isatty(fd):
                    saved[fd] = make_raw(fd, baud)
                else:
                    sys.stderr.write(
                        "warning: fd %d is not a tty, leaving it alone\n" % fd)

        # Drop anything the target already sent. Without this, stale bytes --
        # including the uninitialized header echo in receive.c -- can be
        # misread as an ack.
        termios.tcflush(fdin, termios.TCIFLUSH)

        term = args.terminator.encode("ascii", "strict") if args.terminator else b""
        return send(fdin, fdout, data, args.timeout, args.post_ack_delay, args.byte_delay, term)

    finally:
        for fd, old in saved.items():
            try:
                termios.tcsetattr(fd, termios.TCSADRAIN, old)
            except termios.error:
                pass
        if opened is not None:
            os.close(opened)


if __name__ == "__main__":
    sys.exit(main())
