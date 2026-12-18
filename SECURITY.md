# Security policy

`unplug-test` runs on people's home networks and handles text sent by devices, so
we take security reports seriously.

## Reporting a vulnerability

Please **do not open a public issue** for security problems. Use GitHub's private
reporting instead: open the repository's **Security** tab and choose
**Report a vulnerability**.

Please include what you found, how to reproduce it, and its impact. You will get a
reply as soon as possible. This is a small volunteer project, so there is no fixed
response time.

## What counts as a security issue

For example:

* text from a device or a saved file that can run code, inject terminal control
  sequences, or inject HTML or scripts into the report;
* a way to make the tool scan outside the user's own private network;
* private data (IP or MAC addresses, device names) leaking into the shareable card;
* anything that makes the tool send data off the user's network.

## Supported versions

Only the latest version on the default branch receives fixes.
