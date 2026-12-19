# Copyright (c) Ansible Project
# GNU General Public License v3.0+ (see LICENSES/GPL-3.0-or-later.txt or https://www.gnu.org/licenses/gpl-3.0.txt)
# SPDX-License-Identifier: GPL-3.0-or-later

from __future__ import absolute_import, division, print_function
__metaclass__ = type

import pytest

from ansible_collections.community.routeros.plugins.terminal.routeros import TerminalModule


# Prompt table for the RouterOS terminal plugin.
#
# Every entry is a byte string that is searched with each of the patterns in
# ``TerminalModule.terminal_stdout_re``. network_cli keeps reading until one of them matches,
# so the test asserts whether any of them matches, not which one.
#
# This tests the regular expressions only. It does not test network_cli's buffering,
# windowing or ANSI stripping.
#
# Most prompts are written down from issue reports and pull request descriptions.
# These rows are the final prompt that RouterOS 7.21.5, 7.24.6 and 7.25.2 (CHR) printed
# after the system identity was set to the value in the row: ``ordinary``,
# ``identity-with-parentheses``, ``identity-with-comma``, ``identity-with-colon``,
# ``identity-with-hash``, ``identity-with-plus``, ``identity-with-apostrophe``,
# ``identity-with-non-ascii-escaped``, ``identity-with-dots-captured`` and
# ``identity-long-captured``. RouterOS prints the non-ASCII identity as the literal text
# ``\C3\A4``, not as UTF-8 bytes.

# Prompts that must be recognized.
MATCHING_PROMPTS = [
    # Ordinary prompts
    (b'[admin@MikroTik] > ', 'ordinary'),
    (b'[admin@MikroTik] >', 'ordinary-no-trailing-space'),
    (b'[admin@MikroTik]> ', 'ordinary-no-space-before-arrow'),
    (b'[admin@MikroTik] <SAFE> ', 'safe-mode'),
    (b'[admin@rack1-sw1] > ', 'identity-with-dash'),
    (b'[admin@site.example.lan] > ', 'identity-with-dots'),
    (b'[admin@sw1.example.net] > ', 'identity-with-dots-captured'),
    (b'[admin@sw1-rack1-long-identity-25] > ', 'identity-long-captured'),
    (b'[admin@sw/1] > ', 'identity-with-slash'),
    (b'[admin@sw1 rack1] > ', 'identity-with-space'),
    (b'[first.last@MikroTik] > ', 'username-with-dot'),
    (b'\r\n[admin@MikroTik] > ', 'ordinary-after-output'),
    # Preserved and truncated prompts (examples from pull request #386)
    (b'\r\n\r\r\r\r<[myself@SYSTEM-IDENTIY-NAME] > ', 'truncated-preserved'),
    (b'\r\n\r\r\r\r<myself@VERY-LONG-SYSTEM-IDENTIY-NAME] > ', 'truncated-with-user'),
    (b'\r\n\r\r\r\r<@A_VERYVERY-LONG-SYSTEM-IDENTIY-NAME] > ', 'truncated-with-empty-user'),
    (b'\r\n\r\r\r\r<MY_VERYVERY-LONG-SYSTEM-IDENTIY-NAME] > ', 'truncated-without-user'),
    # Other prompts
    (b'\x1b<', 'escape-less-than'),
    (b'Please press "Enter" to continue!', 'press-enter'),
    (b'Do you want to see the software license? [Y/n]: ', 'license-question'),
    # Identities with characters outside of letters, digits, '_', '-', '.', '/' and space
    # (made-up identities, see issue #229)
    (b'[admin@sw1-(rack1)] > ', 'identity-with-parentheses'),
    (b'[admin@sw1,rack1] > ', 'identity-with-comma'),
    (b'[admin@sw1:rack1] > ', 'identity-with-colon'),
    (b'[admin@sw1#1] > ', 'identity-with-hash'),
    (b'[admin@sw1+a] > ', 'identity-with-plus'),
    (b"[admin@sw1'a] > ", 'identity-with-apostrophe'),
    (b'[admin@sw1@rack1] > ', 'identity-with-at'),
    (b'[admin@r\\C3\\A4ck1] > ', 'identity-with-non-ascii-escaped'),
    (b'[admin@sw1 (rack1)] <SAFE> ', 'identity-with-parentheses-safe-mode'),
    (b'\r\n\r\r\r\r<VERY-LONG-IDENTITY-(rack1)] > ', 'truncated-with-parentheses'),
    (b'\r\n\r\r\r\r<myself@VERY-LONG-IDENTITY,rack1] > ', 'truncated-with-user-and-comma'),
    # The username part is not tried to be told apart from the identity:
    # the username class is unchanged, but '@' is allowed in the identity.
    (b'[user@domain@identity] > ', 'user-at-domain'),
    # Whatever the identity part matched before (it allowed any whitespace, including line breaks)
    # must still match.
    (b'[admin@sw1\nrack1] > ', 'identity-with-newline'),
    (b'[admin@sw1\t\track1] > ', 'identity-with-tabs'),
]


@pytest.mark.parametrize('prompt', [entry[0] for entry in MATCHING_PROMPTS], ids=[entry[1] for entry in MATCHING_PROMPTS])
def test_prompt_matches(prompt):
    assert any(regex.search(prompt) for regex in TerminalModule.terminal_stdout_re), (
        'Expected one of terminal_stdout_re to match %r' % (prompt, ))


# Byte strings that must not be recognized as a prompt.
NON_MATCHING_PROMPTS = [
    # Examples from pull request #386
    (b'[SYSTEM-IDENTIY-NAME] > ', 'bracket-without-user'),
    (b'[@SYSTEM-IDENTIY-NAME] > ', 'bracket-with-empty-user'),
    (b'\r\n\r\r\r\r<MY_VERYVERY-LONG-SYSTEM-IDENTIY-NAME > ', 'truncated-without-closing-bracket'),
    # Near misses
    (b'name: [x] > ', 'bracketed-text-without-user'),
    (b'[admin@sw1] > /system identity print', 'prompt-followed-by-echoed-command'),
    (b'[admin@sw1] >\r\nname: sw1', 'prompt-followed-by-more-output'),
    (b'[admin@sw1]\n > ', 'bracket-and-arrow-split-by-newline'),
    (b'[admin@sw1]\r\n> ', 'bracket-and-arrow-split-by-crlf'),
    (b'[admin@sw1] >> ', 'double-arrow'),
    (b'[admin@sw1] > x', 'arrow-followed-by-text'),
    (b'admin@sw1] > ', 'no-opening-bracket'),
    (b'[admin sw1] > ', 'no-at-sign'),
    (b'[admin@] > ', 'empty-identity'),
    (b'[admin@sw1', 'no-closing-bracket'),
    (b'', 'empty'),
    # An identity containing ']' is not supported
    (b'[admin@sw1]x] > ', 'identity-with-closing-bracket'),
]


@pytest.mark.parametrize('prompt', [entry[0] for entry in NON_MATCHING_PROMPTS], ids=[entry[1] for entry in NON_MATCHING_PROMPTS])
def test_prompt_does_not_match(prompt):
    assert not any(regex.search(prompt) for regex in TerminalModule.terminal_stdout_re), (
        'Expected none of terminal_stdout_re to match %r' % (prompt, ))
