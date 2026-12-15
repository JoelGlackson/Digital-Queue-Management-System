#!/usr/bin/env python
import os
import sys

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'queuemanager.settings')

import django
django.setup()

from daphne.cli import CommandLineInterface
sys.exit(CommandLineInterface.entrypoint())