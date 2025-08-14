#!/usr/bin/env python3
"""
AURA Load Testing Framework
Performs performance and scalability testing under various load conditions
"""

import asyncio
import aiohttp
import time
import json
import sys
import statistics
from typing import Dict, Any, List, Optional, Tuple
from dataclas