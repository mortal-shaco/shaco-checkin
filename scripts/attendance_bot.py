#!/usr/bin/env python3
# name: hadirIn 群考勤提醒
# cron: 0,30 * * * *
# SPDX-License-Identifier: MIT
# qinglong-notification-tasks: 拉取群回复,处理提醒和致谢
# 上游：iggusti/hadirIn，attendance_bot.py（33d35f1bfeebe58d1a7365f82186a54842337f2c）。
# 上游更新：iggusti/hadirIn，attendance_bot.py（6dbbe8c6f5b374f0c544fec38ba58d291fa22235）。
# 上游更新：iggusti/hadirIn，attendance_bot.py（3667584c5a6c5b488bb632611244fae7f6b09dee）。
# 上游更新：iggusti/hadirIn，attendance_bot.py（997f249e342663fe5b6687b2c1f01498022f04c6）。
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
# The above copyright notice and this permission notice shall be included in all
# copies or substantial portions of the Software.
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
# SOFTWARE.

# qinglong-notification-policy: begin
import os as _ql_notify_os
_ql_notify_os.environ["QINGLONG_NOTIFY"] = "0"
# qinglong-notification-policy: end
import asyncio
import datetime as dt
import fcntl
import fnmatch
import hashlib
import http.client
import importlib
import inspect
import json
import os
import random
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from contextlib import contextmanager, redirect_stderr, redirect_stdout
from dataclasses import dataclass, replace
from pathlib import Path

TITLE = "hadirIn 群考勤提醒"
CATALOG_ID = "5913cf8b9b4b763e"
WIB = dt.timezone(dt.timedelta(hours=7), "WIB")
START, END = dt.time(16, 30), dt.time(21, 30)
SLOT_SECONDS = 30 * 60
EARLY_GRACE = dt.timedelta(minutes=2)
EARLY_REPLY_START = dt.time(16)
FINAL_SLOT = dt.time(21)
RETRYABLE_HTTP_CODES = {408, 500, 502, 503, 504}
PEOPLE = ("Ilham", "Nia")
ENABLED = {"1", "true", "yes", "on"}
DISABLED = {"0", "false", "no", "off"}
ICONS = {"success": "✅", "alreadyComplete": "☑️", "skipped": "⏭️", "failure": "❌"}
LEGACY = ("BOT_TOKEN", "CHAT_ID", "ILHAM_ID", "NIA_ID", "NIA_ID_2")
ACCOUNT_SECRETS = ("HADIRIN_ACCOUNTS", *LEGACY, "GH_TOKEN", "REPO")
RELEASE_FILENAME = "attendance_bot.py"
TASKS = ("拉取群回复", "处理提醒和致谢")
SUMMARY_KEYS = {"success": "success", "alreadyComplete": "already_complete",
                "skipped": "skipped", "failure": "failed"}


FIRST_REMINDERS = [
    # English
    "⏰ Friendly check-in reminder\n\nHi {who}, hope your day’s going well! Have you had a chance to check in today? Just drop a quick reply here when you can ✅",
    "⏰ A little check-in nudge\n\nHey {who}, just saying hi with a smile 😊 Have you done your check-in yet? A quick reply here would be lovely ✅",
    "⏰ Gentle reminder\n\nHi {who}, hope you’re having a nice afternoon! Don’t forget to check in — just send a quick message here when you’re ready ✅",
    "⏰ Warm check-in reminder\n\nHey {who}, sending a little reminder your way! Have you checked in today? Let us know with a quick reply 💛",
    "⏰ Quick hello & reminder\n\nHi {who}, hope everything’s going smoothly! When you get a moment, please check in with a short reply here ✅",
    "⏰ Friendly ping\n\nHey {who}, just a warm little ping! Have you checked in for today? A quick “done” here would be perfect 😊",
    "⏰ Sweet reminder\n\nHi {who}, hope you’re doing great today! Please remember to check in — we’d love to hear from you here ✅",
    "⏰ Check-in time\n\nHey {who}, hope your afternoon is treating you kindly! Have you checked in yet? Drop a quick reply when you can 🌼",
    "⏰ Cozy reminder\n\nHi {who}, just a cozy reminder to check in today. A small reply here is all we need ✅",
    "⏰ Afternoon check-in\n\nHey {who}, hope you’re having a good one! Please check in when you have a moment — we’re cheering for you 💫",
    # Indonesian
    "⏰ Pengingat hangat untuk check-in\n\nHai {who}, semoga harimu menyenangkan ya! Sudah sempat check-in belum? Balas sebentar di sini kalau sudah ✅",
    "⏰ Ngingetin dengan sayang\n\nHai {who}, semoga soremu nyaman! Jangan lupa check-in ya, cukup balas singkat di grup ini 😊",
    "⏰ Pengingat kecil\n\nHalo {who}, semoga hari ini baik-baik saja! Sudah check-in belum? Yuk, balas sebentar di sini ya ✅",
    "⏰ Check-in yuk\n\nHai {who}, semoga semuanya lagi lancar ya! Kalau sudah check-in, kabari dengan balasan singkat di sini ya 💛",
    "⏰ Pengingat sore yang hangat\n\nHalo {who}, semoga soremu menyenangkan! Sudah check-in hari ini? Tinggal balas sebentar di sini ya ✅",
    "⏰ Halo hangat sore ini\n\nHai {who}, ngingetin dengan lembut nih 😊 Sudah check-in belum? Balas sebentar di sini ya kalau sudah ✅",
    "⏰ Pengingat lembut\n\nHalo {who}, semoga harimu penuh hal baik! Jangan lupa check-in ya, cukup satu balasan singkat di sini 🌼",
    "⏰ Yuk check-in\n\nHai {who}, semoga semuanya berjalan baik! Sudah check-in hari ini? Kasih kabar sebentar di sini ya ✅",
    "⏰ Pengingat hangat\n\nHalo {who}, semoga sore ini menyenangkan! Kalau sudah check-in, yuk balas singkat di grup ini ya 💫",
    "⏰ Sapaan hangat sore ini\n\nHai {who}, cuma mau ngingetin dengan sayang: sudah check-in belum? Balas di sini ya kalau sudah ✅",
    # Arabic
    "⏰ تذكير لطيف بالحضور\n\nمرحبًا {who}، أتمنى أن يكون اليوم جميلًا! هل تمّ تسجيل الحضور اليوم؟ يكفي إرسال ردّ قصير هنا عند الإمكان ✅",
    "⏰ تذكير دافئ\n\nأهلًا {who}، أتمنى لكم وقتًا لطيفًا! لا تنسوا تسجيل الحضور، ويكفي ردّ قصير هنا 😊",
    "⏰ تذكير لطيف وودود\n\nمرحبًا {who}، نذكّركم بلطف بتسجيل الحضور اليوم. بانتظار ردّكم هنا عندما يتسنّى الوقت ✅",
    "⏰ وقت تسجيل الحضور\n\nأهلًا {who}، أتمنى أن يكون يومكم ميسّرًا! هل تمّ تسجيل الحضور؟ ننتظر ردًّا قصيرًا هنا 💛",
    "⏰ تذكير صغير وودود\n\nمرحبًا {who}، مجرد تذكير لطيف! إذا تمّ تسجيل الحضور، يكفي إرسال ردّ سريع هنا ✅",
    "⏰ تحية وتذكير\n\nأهلًا {who}، أتمنى لكم وقتًا طيبًا! هل تمّ تسجيل الحضور اليوم؟ يكفي الرد هنا بكلمة قصيرة 🌼",
    "⏰ تذكير العصر\n\nمرحبًا {who}، نرسل تذكيرًا دافئًا بتسجيل الحضور. بانتظار ردّ لطيف هنا ✅",
    "⏰ تنبيه لطيف\n\nأهلًا {who}، نتمنى لكم يومًا سعيدًا! لا تنسوا تسجيل الحضور، وردّ بسيط هنا يكفي 😊",
    "⏰ تذكير ودي\n\nمرحبًا {who}، نذكّركم بلطف: هل تمّ تسجيل الحضور؟ يسعدنا وصول ردّكم هنا ✅",
    "⏰ رسالة صغيرة ودافئة\n\nأهلًا {who}، أتمنى أن يكون كل شيء بخير! هل سجّلتم الحضور؟ اتركوا لنا ردًّا سريعًا هنا 💫",
]

FOLLOWUP_REMINDERS = [
    # English
    "⏰ Just a friendly nudge\n\nStill waiting to hear from: {who}.\nNo worries — just send a quick reply here when you’re ready ✅",
    "⏰ Gentle follow-up\n\nHaven’t heard from {who} yet.\nWhenever you get a chance, a quick check-in reply here would be great 😊",
    "⏰ Little reminder\n\nStill waiting on: {who}.\nHope everything’s okay! Please drop a quick check-in message when you can 💛",
    "⏰ Warm nudge\n\nWe’re still missing a check-in from: {who}.\nJust a small reply here is all that’s needed ✅",
    "⏰ Friendly check-in ping\n\n{who}, we’re still waiting to hear from you.\nNo rush — just drop in a quick reply when you’re free 🌼",
    "⏰ Soft reminder\n\nStill no check-in from: {who}.\nSending a gentle nudge your way — please reply here when you can ✅",
    "⏰ Quick follow-up\n\nWe haven’t heard from {who} yet.\nA tiny reply here will do the trick! 😊",
    "⏰ Cozy reminder\n\nStill waiting for: {who}.\nHope your day is going well — please check in with a quick message here 💫",
    "⏰ Just checking in again\n\n{who}, we’re still looking out for your check-in.\nSend a quick reply here whenever it’s convenient ✅",
    "⏰ Kind reminder\n\nStill missing: {who}.\nNo pressure, just a little reminder to check in when you can 💛",
    # Indonesian
    "⏰ Ngingetin lagi dengan lembut\n\nYang belum balas: {who}.\nNggak apa-apa, kalau sudah sempat langsung balas singkat di sini ya ✅",
    "⏰ Pengingat lanjutan\n\nMasih menunggu kabar dari: {who}.\nSemoga semuanya baik — jangan lupa check-in ya 😊",
    "⏰ Pengingat kecil lagi\n\nBelum ada balasan dari: {who}.\nKalau sudah sempat, yuk balas sebentar di sini ya 💛",
    "⏰ Sapaan lembut\n\nYang belum check-in: {who}.\nSantai saja, tapi jangan lupa kabari di sini ya kalau sudah ✅",
    "⏰ Masih menunggu nih\n\nMasih menunggu balasan dari: {who}.\nBalas singkat saja di sini kalau sudah check-in ya 🌼",
    "⏰ Pengingat lembut\n\nBelum ada kabar dari: {who}.\nSemoga harinya lancar! Jangan lupa balas di sini ya ✅",
    "⏰ Check-in lagi yuk\n\nYang masih belum balas: {who}.\nTinggal satu balasan singkat kok, ditunggu ya 😊",
    "⏰ Pengingat hangat\n\nMasih belum ada check-in dari: {who}.\nKalau sudah siap, balas singkat di sini ya 💫",
    "⏰ Ngingetin pelan-pelan\n\nBelum check-in: {who}.\nNggak buru-buru kok, tapi jangan lupa ya. Balas di sini kalau sudah ✅",
    "⏰ Masih ditunggu\n\nMasih menunggu {who} untuk check-in.\nKabari lewat balasan singkat di sini ya, terima kasih 💛",
    # Arabic
    "⏰ تذكير لطيف مرة أخرى\n\nما زلنا ننتظر ردّ: {who}.\nلا بأس، يمكنكم الرد هنا عند الاستعداد ✅",
    "⏰ متابعة ودودة\n\nلم يصلنا تسجيل حضور من: {who}.\nنتمنى أن يكون كل شيء بخير! ننتظر ردًّا قصيرًا هنا 😊",
    "⏰ تذكير بسيط\n\nما زلنا بانتظار: {who}.\nعندما يتسنّى الوقت، أرسلوا ردًّا سريعًا هنا 💛",
    "⏰ تنبيه لطيف\n\nننتظر تسجيل الحضور من: {who}.\nيكفي ردّ قصير هنا عندما يكون الوقت مناسبًا ✅",
    "⏰ تذكير خفيف\n\nلم يصلنا ردّ من: {who} بعد.\nأرسلوا رسالة قصيرة هنا عند الإمكان 🌼",
    "⏰ متابعة دافئة\n\nما زلنا بانتظار: {who}.\nتذكير لطيف فقط — يكفي الرد هنا في الوقت المناسب ✅",
    "⏰ تنبيه ودي\n\nلم يصلنا تسجيل حضور من: {who} حتى الآن.\nردّ قصير هنا سيكون كافيًا 😊",
    "⏰ رسالة تذكير لطيفة\n\nننتظر ردًّا من: {who}.\nنتمنى لكم وقتًا طيبًا، ولا تنسوا الرد هنا 💫",
    "⏰ نذكّركم بلطف\n\nما زلنا ننتظر تسجيل حضور: {who}.\nبانتظار ردّ قصير هنا ✅",
    "⏰ تذكير لطيف\n\nما زلنا بانتظار ردّ: {who}.\nيكفي إرسال كلمة بسيطة هنا عند الإمكان 💛",
]

THANK_YOU_MESSAGES = [
    # English
    "✅ All checked in!\n\nThank you, Ilham and Nia — really appreciate you both. Have a lovely rest of your day!",
    "✅ Everyone’s checked in!\n\nThanks so much, Ilham and Nia! So glad to hear from you both. Have a cozy evening 💛",
    "✅ All done!\n\nBig thanks to Ilham and Nia for checking in. Wishing you both a wonderful rest of the day!",
    "✅ Check-in complete!\n\nThank you, Ilham and Nia — you’re the best! Have a warm and relaxing evening 😊",
    "✅ All set!\n\nThanks, Ilham and Nia! Appreciate you both checking in. Enjoy the rest of your day 🌼",
    "✅ We’re all good!\n\nThank you both, Ilham and Nia. So happy to have you checked in — have a lovely evening!",
    "✅ Done and dusted!\n\nThanks a lot, Ilham and Nia! Really appreciate the quick check-in. Have a great rest of your day 💫",
    "✅ All checked in!\n\nWarm thanks to Ilham and Nia. Hope the rest of your evening is peaceful and nice!",
    "✅ Complete!\n\nThank you, Ilham and Nia, for checking in. Sending you both good vibes for the rest of the day 😊",
    "✅ All here!\n\nThanks, Ilham and Nia! Lovely to hear from you both — have a beautiful evening 💛",
    # Indonesian
    "✅ Sudah lengkap!\n\nTerima kasih, Ilham dan Nia — senang banget sudah check-in semua. Semoga malamnya menyenangkan ya!",
    "✅ Semua sudah hadir!\n\nMakasih banyak, Ilham dan Nia! Kalian keren. Selamat beristirahat dan semoga malamnya indah 💛",
    "✅ Check-in beres!\n\nTerima kasih ya, Ilham dan Nia. Senang dengar kabarnya — semoga sisa harinya hangat dan nyaman 😊",
    "✅ Lengkap semua!\n\nMakasih Ilham dan Nia sudah check-in. Semoga malam kalian menyenangkan dan penuh ketenangan 🌼",
    "✅ Sudah absen semua!\n\nTerima kasih banyak, Ilham dan Nia! Semoga sisa hari ini berjalan baik dan menyenangkan ya 💫",
    "✅ Sip, lengkap!\n\nMakasih ya Ilham dan Nia sudah kabari. Semoga malamnya nyaman dan hati tetap hangat 😊",
    "✅ Semua sudah check-in!\n\nTerima kasih, Ilham dan Nia. Senang semuanya sudah lengkap — selamat menikmati sisa hari ini!",
    "✅ Beres semua!\n\nMakasih banyak buat Ilham dan Nia. Semoga malam ini tenang, nyaman, dan menyenangkan 💛",
    "✅ Lengkap!\n\nTerima kasih Ilham dan Nia sudah check-in hari ini. Semoga sisa harinya manis dan menyenangkan ya 🌼",
    "✅ Sudah komplet!\n\nMakasih ya, Ilham dan Nia! Senang banget kalian sudah check-in. Semoga malamnya indah 💫",
    # Arabic
    "✅ تمّ تسجيل الحضور!\n\nشكرًا لكما، إلهام ونيا — سعدنا جدًا بردّكما. نتمنى لكما أمسية لطيفة!",
    "✅ اكتمل الحضور!\n\nشكرًا جزيلًا، إلهام ونيا! سعدنا بسماع أخباركما. نتمنى لكما أمسية جميلة 💛",
    "✅ تمّ التجاوب!\n\nشكرًا لكما، إلهام ونيا، على التسجيل. نتمنى لكما أمسية هادئة وممتعة 😊",
    "✅ الجميع حاضر!\n\nشكرًا إلهام ونيا! نقدّر تجاوبكما. نتمنى لكما أمسية دافئة وجميلة 🌼",
    "✅ اكتمل كل شيء!\n\nشكرًا من القلب، إلهام ونيا. سعدنا بتسجيل حضوركما — نتمنى لكما وقتًا ممتعًا 💫",
    "✅ تمّ الحضور!\n\nشكرًا لكما، إلهام ونيا. وجودكما يسعدنا دائمًا — نتمنى لكما أمسية رائعة!",
    "✅ اكتمل التسجيل!\n\nشكرًا جزيلًا إلهام ونيا! نتمنى لكما مساءً هادئًا وسعيدًا 😊",
    "✅ كل شيء تمام!\n\nشكرًا لكما، إلهام ونيا، على الرد السريع. نتمنى لكما أمسية مليئة بالراحة 💛",
    "✅ تمّ!\n\nشكرًا إلهام ونيا، سعدنا بتسجيل حضوركما اليوم. نتمنى لكما أمسية لطيفة وجميلة 🌼",
    "✅ الحضور مكتمل!\n\nشكرًا لكما، إلهام ونيا. ممتنون لكما — نتمنى لكما أمسية سعيدة 💫",
]


# Used only on Nia's school-holiday dates, when Ilham is the only person
# expected. These messages name Ilham alone so Nia is not asked to reply.
THANK_YOU_SOLO_MESSAGES = [
    # English
    "✅ You’re all set!\n\nThank you, Ilham — really appreciate the check-in. Have a lovely rest of your day!",
    "✅ Check-in complete!\n\nThanks so much, Ilham! Glad to hear from you. Enjoy a cozy evening 💛",
    "✅ All done!\n\nBig thanks to Ilham for checking in. Wishing you a wonderful rest of the day!",
    "✅ You’re checked in!\n\nThank you, Ilham — you’re the best! Have a warm and relaxing evening 😊",
    "✅ All set!\n\nThanks, Ilham! Appreciate you checking in. Enjoy the rest of your day 🌼",
    "✅ We’re all good!\n\nThank you, Ilham. So happy to have you checked in — have a lovely evening!",
    "✅ Done and dusted!\n\nThanks a lot, Ilham! Really appreciate the quick check-in. Have a great rest of your day 💫",
    "✅ You’re all checked in!\n\nWarm thanks to Ilham. Hope the rest of your evening is peaceful and nice!",
    "✅ Complete!\n\nThank you, Ilham, for checking in. Sending you good vibes for the rest of the day 😊",
    "✅ Got your check-in!\n\nThanks, Ilham! Lovely to hear from you — have a beautiful evening 💛",
    # Indonesian
    "✅ Sudah tercatat!\n\nTerima kasih, Ilham — senang banget sudah check-in. Semoga malamnya menyenangkan ya!",
    "✅ Kamu sudah hadir!\n\nMakasih banyak, Ilham! Kamu keren. Selamat beristirahat dan semoga malamnya indah 💛",
    "✅ Check-in beres!\n\nTerima kasih ya, Ilham. Senang dengar kabarnya — semoga sisa harinya hangat dan nyaman 😊",
    "✅ Check-in selesai!\n\nMakasih Ilham sudah check-in. Semoga malamnya menyenangkan dan penuh ketenangan 🌼",
    "✅ Sudah absen!\n\nTerima kasih banyak, Ilham! Semoga sisa hari ini berjalan baik dan menyenangkan ya 💫",
    "✅ Sip, beres!\n\nMakasih ya Ilham sudah kabari. Semoga malamnya nyaman dan hati tetap hangat 😊",
    "✅ Kamu sudah check-in!\n\nTerima kasih, Ilham. Senang sudah terima kabarnya — selamat menikmati sisa hari ini!",
    "✅ Beres deh!\n\nMakasih banyak buat Ilham. Semoga malam ini tenang, nyaman, dan menyenangkan 💛",
    "✅ Sudah beres!\n\nTerima kasih Ilham sudah check-in hari ini. Semoga sisa harinya manis dan menyenangkan ya 🌼",
    "✅ Check-in aman!\n\nMakasih ya, Ilham! Senang banget kamu sudah check-in. Semoga malamnya indah 💫",
    # Arabic
    "✅ تمّ تسجيل حضورك!\n\nشكرًا لك، إلهام — سعدنا جدًا بردّك. نتمنى لك أمسية لطيفة!",
    "✅ اكتمل الحضور!\n\nشكرًا جزيلًا، إلهام! سعدنا بسماع أخبارك. نتمنى لك أمسية جميلة 💛",
    "✅ تمّ التجاوب!\n\nشكرًا لك، إلهام، على التسجيل. نتمنى لك أمسية هادئة وممتعة 😊",
    "✅ أنت حاضر!\n\nشكرًا إلهام! نقدّر تجاوبك. نتمنى لك أمسية دافئة وجميلة 🌼",
    "✅ اكتمل كل شيء!\n\nشكرًا من القلب، إلهام. سعدنا بتسجيل حضورك — نتمنى لك وقتًا ممتعًا 💫",
    "✅ تمّ الحضور!\n\nشكرًا لك، إلهام. وجودك يسعدنا دائمًا — نتمنى لك أمسية رائعة!",
    "✅ اكتمل التسجيل!\n\nشكرًا جزيلًا إلهام! نتمنى لك مساءً هادئًا وسعيدًا 😊",
    "✅ كل شيء تمام!\n\nشكرًا لك، إلهام، على الرد السريع. نتمنى لك أمسية مليئة بالراحة 💛",
    "✅ تمّ!\n\nشكرًا إلهام، سعدنا بتسجيل حضورك اليوم. نتمنى لك أمسية لطيفة وجميلة 🌼",
    "✅ الحضور مكتمل!\n\nشكرًا لك، إلهام. ممتنون لك — نتمنى لك أمسية سعيدة 💫",
]


# qinglong-random-text: begin
import json as _ql_text_json
import random as _ql_text_random
import re as _ql_text_re
import urllib.error as _ql_text_error
import urllib.request as _ql_text_request

_QL_RANDOM_TEXT_URL = "https://v1.hitokoto.cn/?encode=json"
_QL_RANDOM_TEXT_FALLBACKS = (
    "保持热爱，奔赴山海。",
    "一路向前，沿途都是风景。",
    "今天也是元气满满的一天。",
    "心中有方向，脚下有力量。",
    "享受旅程，也享受抵达。",
)


def _ql_text_one_line(value):
    if not isinstance(value, str):
        return ""
    return _ql_text_re.sub(r"[\s\x00-\x1f\x7f\u202a-\u202e\u2066-\u2069]+", " ", value).strip()


def fetch_random_text(timeout=8.0, max_length=280):
    """Read a public sentence without sending account headers or parameters."""
    req = _ql_text_request.Request(
        _QL_RANDOM_TEXT_URL,
        method="GET",
        headers={"Accept": "application/json", "User-Agent": "qinglong-random-text/1.0"},
    )
    try:
        with _ql_text_request.urlopen(req, timeout=timeout) as response:
            raw = response.read(16_385)
            if len(raw) > 16_384:
                return None, "文案接口响应超过 16 KiB"
            charset = response.headers.get_content_charset() or "utf-8"
            payload = _ql_text_json.loads(raw.decode(charset))
    except _ql_text_error.HTTPError as error:
        code = error.code
        if error.fp is not None:
            error.close()
        return None, f"HTTP {code}"
    except TimeoutError:
        return None, "文案请求超时"
    except OSError:
        return None, "文案网络请求失败"
    except (ValueError, LookupError, RecursionError):
        return None, "文案接口未返回有效 JSON"

    if not isinstance(payload, dict):
        return None, "文案响应格式无效"
    text = _ql_text_one_line(payload.get("hitokoto"))
    if not text or text.startswith("TASK_SUMMARY="):
        return None, "接口未返回有效文案"
    source = _ql_text_one_line(payload.get("from"))
    author = _ql_text_one_line(payload.get("from_who"))
    if source and author:
        text = f"{text} —— {author}《{source}》"
    elif source:
        text = f"{text} ——《{source}》"
    elif author:
        text = f"{text} —— {author}"
    if len(text) > max_length:
        return None, f"接口文案超过 {max_length} 字"
    return text, None


def random_text(fallbacks=(), *, dry_run=False, timeout=8.0, max_length=280):
    """Return one line and an optional reason for using a local fallback."""
    if dry_run:
        error = "断网预演"
    else:
        text, error = fetch_random_text(timeout=timeout, max_length=max_length)
        if text:
            return text, None
    options = [_ql_text_one_line(value) for value in fallbacks]
    local = [value for value in options if value and len(value) <= max_length and not value.startswith("TASK_SUMMARY=")]
    if not local:
        local = [value[:max_length] for value in _QL_RANDOM_TEXT_FALLBACKS]
    return _ql_text_random.choice(local), error
# qinglong-random-text: end


def daily_pick(options, today, purpose):
    """Pick one message variant deterministically for the given day."""
    return random.Random(f"{today}:{purpose}").choice(options)



class TaskError(Exception):
    """The message contains only a fixed diagnostic or a numeric HTTP status."""


class Rejected(TaskError):
    """Telegram explicitly rejected the operation."""


@dataclass
class Account:
    token: str
    chat: int
    participants: dict


@dataclass(frozen=True)
class Options:
    force: bool = False
    style: str = "classic"
    early_window: bool = False
    group_commands: bool = False


def load_options():
    style = os.getenv("HADIRIN_MESSAGE_STYLE", "classic").strip().lower() or "classic"
    if style not in ("classic", "multilingual", "multilingual-rotate"):
        raise TaskError("HADIRIN_MESSAGE_STYLE 配置无效")
    return Options(enabled("FORCE"), style, enabled("HADIRIN_EARLY_WINDOW"), enabled("HADIRIN_GROUP_COMMANDS"))


def calendar_value(name, default):
    raw = os.getenv(name, "").strip()
    try:
        return json.loads(raw) if raw else default
    except (ValueError, RecursionError):
        raise TaskError(f"{name} 必须使用有效的 JSON") from None


def calendar_date(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", value):
        raise ValueError
    return dt.date.fromisoformat(value)


def load_calendars():
    holidays = calendar_value("HADIRIN_HOLIDAYS", {})
    try:
        if not isinstance(holidays, dict) or any(not isinstance(item, (str, dict)) for item in holidays.values()):
            raise ValueError
        dates = {calendar_date(date) for date in holidays}
    except ValueError:
        raise TaskError("HADIRIN_HOLIDAYS 须为以有效日期作为键的对象") from None

    school = calendar_value("HADIRIN_NIA_OFF", {"ranges": []})
    try:
        if not isinstance(school, dict) or not isinstance(school.get("ranges"), list):
            raise ValueError
        ranges = []
        for item in school["ranges"]:
            start, end = calendar_date(item["start"]), calendar_date(item["end"])
            if start > end:
                raise ValueError
            ranges.append((start, end))
    except (TypeError, KeyError, ValueError):
        raise TaskError("HADIRIN_NIA_OFF 须包含有效且按先后排列的日期区间") from None
    return dates, ranges


def enabled(name):
    return os.getenv(name, "").strip().lower() in ENABLED


def log(message):
    print(f"[{dt.datetime.now():%H:%M:%S}] {message}", flush=True)


def account_rows():
    rows = []
    for line in os.getenv("HADIRIN_ACCOUNTS", "").splitlines():
        if line.strip():
            fields, _, token = line.partition("|")
            rows.append((token.strip(), [field.strip() for field in fields.split(",")]))
    legacy = [os.getenv(key, "").strip() for key in LEGACY]
    if any(legacy):
        rows.append((legacy[0], legacy[1:]))

    accounts = []
    tokens = Counter()
    seen = set()
    for token, fields in rows:
        try:
            account = parse_account(token, fields)
        except TaskError as error:
            accounts.append((token, error))
        else:
            key = token, account.chat, tuple(sorted(account.participants.items()))
            if key in seen:
                continue
            seen.add(key)
            accounts.append((token, account))
        if token:
            tokens[token] += 1
    return [
        TaskError("同一机器人令牌对应互相冲突的配置")
        if tokens[token] > 1 else account
        for token, account in accounts
    ]


def parse_account(token, fields):
    if not re.fullmatch(r"[0-9]+:[A-Za-z0-9_-]+", token):
        raise TaskError("机器人令牌格式无效")
    if len(fields) not in (3, 4):
        raise TaskError("账号行应包含群编号和两位成员编号，可追加 Nia 的备用编号")
    try:
        chat, ilham, nia = map(int, fields[:3])
        alternate = int(fields[3] or 0) if len(fields) == 4 else 0
    except ValueError:
        raise TaskError("群编号和成员编号必须是整数") from None
    if not chat or ilham <= 0 or nia <= 0 or alternate < 0 or ilham in (nia, alternate):
        raise TaskError("群编号不可为零，两位成员的编号须为不同的正整数")
    participants = {ilham: PEOPLE[0], nia: PEOPLE[1]}
    if alternate:
        participants[alternate] = PEOPLE[1]
    return Account(token, chat, participants)


class DenyRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Telegram:
    def __init__(self, token):
        self.base = f"https://api.telegram.org/bot{token}/"
        self.http = urllib.request.build_opener(DenyRedirects())

    @staticmethod
    def read_response(stream):
        raw = stream.read(2 * 1024 * 1024 + 1)
        if len(raw) > 2 * 1024 * 1024:
            raise TaskError("Telegram 响应超过大小上限")
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise TaskError("Telegram 响应格式无效")
        return data

    def call(self, method, fields):
        request = urllib.request.Request(
            self.base + method, data=urllib.parse.urlencode(fields).encode(), method="POST"
        )
        read_only = method in ("getMe", "getUpdates")
        for attempt in range(4):
            try:
                with self.http.open(request, timeout=30) as response:
                    status = response.status
                    data = self.read_response(response)
            except urllib.error.HTTPError as error:
                status = error.code
                with error:
                    if read_only and status in RETRYABLE_HTTP_CODES and attempt < 3:
                        log("⚠️ Telegram 查询暂时不可用，等待后重试")
                        time.sleep(2 ** attempt)
                        continue
                    if not 400 <= status < 500 or status == 408:
                        raise TaskError(f"Telegram HTTP {status}，请求结果无法确认") from None
                    try:
                        data = self.read_response(error)
                    except (TaskError, OSError, ValueError, http.client.HTTPException, RecursionError):
                        data = {}
            except (OSError, ValueError, http.client.HTTPException, RecursionError):
                if read_only and attempt < 3:
                    log("⚠️ Telegram 查询连接或响应异常，等待后重试")
                    time.sleep(2 ** attempt)
                    continue
                raise TaskError("Telegram 连接失败、超时或返回无效数据") from None

            code = data.get("error_code")
            if read_only and data.get("ok") is False and type(code) is int and code in RETRYABLE_HTTP_CODES and attempt < 3:
                log("⚠️ Telegram 查询暂时失败，等待后重试")
                time.sleep(2 ** attempt)
                continue
            if status == 429 or (data.get("ok") is False and code == 429):
                if attempt == 3:
                    raise Rejected("Telegram 限流，已用完重试次数")
                parameters = data.get("parameters")
                delay = parameters.get("retry_after", 5) if isinstance(parameters, dict) else 5
                if type(delay) is not int:
                    delay = 5
                log("⚠️ Telegram 限流，等待后重试")
                time.sleep(min(max(delay + 1, 1), 30))
                continue
            if 200 <= status < 300 and data.get("ok") is True and "result" in data:
                return data["result"]
            if 400 <= status < 500 or (
                data.get("ok") is False and type(code) is int and 400 <= code < 500 and code != 408
            ):
                safe_code = code if type(code) is int and 400 <= code < 500 else status
                raise Rejected(f"Telegram 拒绝请求（错误码 {safe_code}）")
            raise TaskError("Telegram 未确认业务成功")


class OfflineTelegram:
    """Exercise the same request and decision paths with fixed, local responses."""

    def __init__(self, account):
        self.account = account
        self.updates = []
        self.sent = []

    def call(self, method, fields):
        if method == "getUpdates":
            return [item for item in self.updates if item["update_id"] >= fields["offset"]][:100]
        if method == "getMe":
            return {"is_bot": True, "username": "QinglongAttendanceBot"}
        if method == "sendMessage" and fields["chat_id"] == self.account.chat:
            self.sent.append(fields["text"])
            return {"message_id": len(self.sent), "chat": {"id": self.account.chat}}
        raise TaskError("离线模拟收到未知请求")


def new_day(now, offset):
    return {"date": now.date().isoformat(), "offset": offset, "replied": [], "last_sent": 0,
            "last_slot": -1, "thanked": False, "pending": None}


@contextmanager
def local_state(account):
    configured = os.getenv("HADIRIN_STATE_DIR")
    root = Path(configured).expanduser() if configured else (
        Path(os.getenv("XDG_STATE_HOME") or Path.home() / ".local/state") / "hadirin"
    )
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    bot_key = hashlib.sha256(account.token.encode()).hexdigest()
    state_key = hashlib.sha256(f"{bot_key}|{account.chat}".encode()).hexdigest()
    state_path = root / f"{state_key}.json"
    with (root / f"{bot_key}.lock").open("a") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise TaskError("同一机器人已有任务运行") from None
        try:
            with state_path.open(encoding="utf-8") as source:
                state = json.load(source)
        except FileNotFoundError:
            state = None
        except ValueError:
            raise TaskError("本地状态无效，已停止该账号") from None
        if state is not None:
            validate_state(state)
        yield state, lambda value: write_state(state_path, value)


def validate_state(state):
    if not isinstance(state, dict):
        raise TaskError("本地状态无效，已停止该账号")
    pending = state.get("pending")
    status_update = state.get("status_update")
    followup = state.get("last_followup")
    excused = state.get("excused", [])
    if (
        not isinstance(state.get("date"), str)
        or type(state.get("offset")) is not int or state["offset"] < 0
        or not isinstance(state.get("replied"), list)
        or any(name not in PEOPLE for name in state["replied"])
        or not isinstance(excused, list) or any(name not in PEOPLE for name in excused)
        or type(state.get("last_slot")) is not int
        or type(state.get("thanked")) is not bool
        or status_update is not None and (
            type(status_update) is not int or not 0 <= status_update < state["offset"]
        )
        or followup is not None and (
            type(followup) is not int or not 0 <= followup < len(FOLLOWUP_REMINDERS)
        )
        or pending is not None and (
            not isinstance(pending, dict) or pending.get("action") not in ("reminder", "thanks")
            or type(pending.get("slot")) is not int
        )
    ):
        raise TaskError("本地状态无效，已停止该账号")


def write_state(path, state):
    temp_path = None
    try:
        with tempfile.NamedTemporaryFile(mode="w", dir=path.parent, encoding="utf-8", delete=False) as target:
            temp_path = Path(target.name)
            json.dump(state, target, ensure_ascii=False, allow_nan=False)
            target.flush()
            os.fsync(target.fileno())
        temp_path.replace(path)
    finally:
        if temp_path is not None:
            temp_path.unlink(missing_ok=True)


def public_identity(user, account):
    first, last = user.get("first_name"), user.get("last_name")
    name = " ".join(part for part in (first, last) if isinstance(part, str) and part)
    for value in (user.get("username"), name):
        if (
            isinstance(value, str) and value and value.isprintable()
            and account.token not in value
            and not re.search(r"\d+:[A-Za-z0-9_-]+|(?<!\w)\+?(?:\d[ ().-]*){7,}(?!\w)", value)
        ):
            return value
    return ""


def group_command(message):
    text = message.get("text")
    parts = text.strip().split(maxsplit=1) if isinstance(text, str) else []
    if not parts:
        return None
    name, at, recipient = parts[0].lower().partition("@")
    if at and not recipient:
        return None
    if name not in ("/off", "/cuti", "/izin", "/status"):
        return None
    return name, recipient, parts[1].strip().lower() if len(parts) > 1 else ""


def collect_replies(api, account, state, now, save, show_identities, options,
                    excused, queue_status):
    reply_start = EARLY_REPLY_START if options.early_window else START
    day_start = dt.datetime.combine(now.date(), dt.time(), tzinfo=WIB)
    reply_start_ts = dt.datetime.combine(now.date(), reply_start, tzinfo=WIB).timestamp()
    midnight_ts = day_start.timestamp()
    next_day_ts = (day_start + dt.timedelta(days=1)).timestamp()
    bot_username = None
    update_count = 0

    def inspect_update(item, offset):
        nonlocal bot_username
        if not isinstance(item, dict) or type(item.get("update_id")) is not int or item["update_id"] < offset:
            raise TaskError("Telegram 更新编号无效")
        message = item.get("message") or item.get("edited_message")
        if message is None:
            return "⏭️", "其他类型更新"
        if not isinstance(message, dict) or not isinstance(message.get("chat"), dict):
            raise TaskError("Telegram 群消息格式无效")
        if message["chat"].get("id") != account.chat:
            return "⏭️", "其他群更新"
        sender = message.get("from")
        if sender is None:
            return "⏭️", "没有可识别的发送者"
        if not isinstance(sender, dict) or type(sender.get("id")) is not int or type(message.get("date")) is not int:
            raise TaskError("Telegram 回复信息格式无效")
        name = account.participants.get(sender["id"])
        if sender.get("is_bot") or not name:
            return "⏭️", "不属于考勤成员"
        identity = public_identity(sender, account) if show_identities else ""
        actor = f"{name}（{identity}）" if identity else name
        timestamp = message["date"]
        command = group_command(message) if options.group_commands else None
        if command:
            verb, recipient, argument = command
            if item.get("message") is not message:
                return "⏭️", "编辑后的消息不执行群命令"
            if not midnight_ts <= timestamp < next_day_ts:
                return "⏭️", "群命令不在本考勤日"
            if recipient:
                if bot_username is None:
                    bot = api.call("getMe", {})
                    username = bot.get("username") if isinstance(bot, dict) and bot.get("is_bot") is True else None
                    if not isinstance(username, str) or not username:
                        raise TaskError("Telegram 未确认机器人用户名")
                    bot_username = username.lower()
                if recipient != bot_username:
                    return "⏭️", "群命令发给其他机器人"
            if verb == "/status":
                if argument or not queue_status:
                    return "⏭️", f"{actor} 的状态命令已跳过"
                previous = state.get("status_update")
                if previous is None or item["update_id"] > previous:
                    state["status_update"] = item["update_id"]
                return "✅", f"已登记 {actor} 的状态查询"
            if argument and argument != name.lower():
                return "⏭️", f"{actor} 仅可登记本人请假"
            if name in state["replied"] or name in excused:
                return "☑️", f"{name} 已登记"
            excused.append(name)
            state["excused"] = excused
            return "✅", f"已确认 {actor} 本人请假"
        if not reply_start_ts <= timestamp < next_day_ts:
            return "⏭️", f"{actor} 的消息不在回复时段"
        if name in state["replied"]:
            return "☑️", f"{actor} 已确认回复"
        state["replied"].append(name)
        return "✅", f"已确认 {actor} 回复"

    for _ in range(10):
        offset = state["offset"]
        updates = api.call("getUpdates", {"offset": offset})
        if not isinstance(updates, list) or len(updates) > 100:
            raise TaskError("Telegram 更新列表格式无效")
        total = len(updates)
        log(f"更新批次 · 计划 {total} 条")
        processed = 0
        reported = 0
        try:
            for processed, item in enumerate(updates, 1):
                started = time.monotonic()
                try:
                    icon, detail = inspect_update(item, offset)
                except TaskError as error:
                    log(f"❌ 更新 {processed}/{total} · {error}（{time.monotonic() - started:.2f} 秒）")
                    raise
                log(f"{icon} 更新 {processed}/{total} · {detail}（{time.monotonic() - started:.2f} 秒）")
                if processed % 10 == 0:
                    log(f"📊 更新进度：{processed}/{total}（{processed / total:.1%}）")
                    reported = processed
        finally:
            if not total or processed != reported:
                percent = processed / total if total else 0
                log(f"📊 更新进度：{processed}/{total}（{percent:.1%}）")
        if updates:
            state["offset"] = max(item["update_id"] for item in updates) + 1
            save(state)  # Save replies and commands before acknowledging the batch.
            update_count += total
        if total < 100:
            return update_count
    raise TaskError("Telegram 仍有待处理更新，本轮暂缓发送")


def attendance_slot(now, options):
    if not options.early_window:
        return int(now.timestamp() // SLOT_SECONDS)
    slot = int((now + EARLY_GRACE).timestamp() // SLOT_SECONDS)
    final_slot = int(dt.datetime.combine(now.date(), FINAL_SLOT, tzinfo=WIB).timestamp() // SLOT_SECONDS)
    return slot if options.force else min(slot, final_slot)


def attendance_message(state, action, first_run, missing, expected, excused, style):
    multilingual = style != "classic"
    if action == "thanks":
        if any(name in excused and name not in state["replied"] for name in expected):
            return "✅ Today's attendance is complete.\nThanks for checking in or letting us know you’re away.", None
        if len(expected) == 1:
            if multilingual:
                return daily_pick(THANK_YOU_SOLO_MESSAGES, state["date"], "thanks_solo"), None
            return "✅ Check-in confirmed.\nThank you, Ilham — have a productive day.", None
        if multilingual:
            return daily_pick(THANK_YOU_MESSAGES, state["date"], "thanks"), None
        return "✅ Both check-ins confirmed.\nThank you, Ilham and Nia — have a productive day.", None
    who = ", ".join(missing)
    if multilingual:
        if not first_run and style == "multilingual-rotate":
            previous = state.get("last_followup")
            candidates = [i for i in range(len(FOLLOWUP_REMINDERS)) if i != previous]
            if not candidates:
                candidates = list(range(len(FOLLOWUP_REMINDERS)))
            index = random.choice(candidates)
            return FOLLOWUP_REMINDERS[index].format(who=who), index
        options, purpose = (FIRST_REMINDERS, "first") if first_run else (FOLLOWUP_REMINDERS, "followup")
        return daily_pick(options, state["date"], purpose).format(who=who), None
    if first_run:
        return f"⏰ Attendance reminder 16:30 WIB\n\nHave you checked in today, {who}?\nReply in the group ✅", None
    return f"⏰ Attendance reminder\n\nStill no reply from: {who}.\nHave you checked in? Reply in the group ✅", None


def send_group_message(api, account, text, show_identities):
    result = api.call("sendMessage", {"chat_id": account.chat, "text": text})
    if (
        not isinstance(result, dict) or type(result.get("message_id")) is not int
        or not 0 < result["message_id"] or not isinstance(result.get("chat"), dict)
        or result["chat"].get("id") != account.chat
    ):
        raise TaskError("Telegram 未确认群消息送达")
    sender = result.get("from")
    identity = public_identity(sender, account) if show_identities and isinstance(sender, dict) else ""
    if identity:
        log(f"✅ 发送身份 {identity}")


def send_status(api, account, state, expected, excused, save, show_identities):
    # Reserve the status response before sending. Only an explicit rejection
    # permits retrying it, since Telegram has no idempotency key for sendMessage.
    request = state.pop("status_update", None)
    if request is None:
        return False
    pending = [name for name in expected if name not in state["replied"] and name not in excused]
    lines = [
        "📋 Today's check-in status",
        f"• Expected: {', '.join(expected)}",
        f"• Replied: {', '.join(state['replied']) or '-'}",
        f"• Pending: {', '.join(pending) or '-'}",
    ]
    if excused:
        lines.append(f"• Excused: {', '.join(excused)}")
    if expected == ("Ilham",):
        lines.append("• Note: Nia off")
    save(state)
    try:
        send_group_message(api, account, "\n".join(lines), show_identities)
    except Rejected:
        state["status_update"] = request
        save(state)
        raise
    return True


def send_attendance(api, account, state, now, options, expected, excused, save,
                    show_identities, *, first_run=False):
    missing = [name for name in expected if name not in state["replied"] and name not in excused]
    slot = attendance_slot(now, options)
    saved = state.get("pending")
    if saved and (saved["action"] == "thanks" or saved["slot"] >= slot):
        raise TaskError("上次群消息结果无法确认，本轮暂缓重发")
    if not missing:
        if state["thanked"]:
            return "alreadyComplete", "当日考勤已完成，已发送过致谢", False
        action = "thanks"
    elif slot <= state["last_slot"] and not options.force:
        return "alreadyComplete", "当前半小时时段已发送提醒", False
    else:
        action = "reminder"

    message, followup = attendance_message(state, action, first_run, missing, expected, excused, options.style)
    state["pending"] = {"action": action, "slot": slot}
    save(state)
    try:
        send_group_message(api, account, message, show_identities)
    except Rejected:
        state["pending"] = None
        save(state)
        raise
    state["pending"] = None
    state["last_sent"] = now.timestamp()
    state["last_slot"] = slot
    if action == "thanks":
        state["thanked"] = True
    if followup is not None:
        state["last_followup"] = followup
    save(state)
    detail = "群内致谢已确认" if action == "thanks" else f"群内提醒已确认（待回复 {len(missing)} 人）"
    return "success", detail, True


def stage(results, number, operation, simulated=False):
    started = time.monotonic()
    name = TASKS[number - 1]
    step = f"阶段 {number}/{len(TASKS)}"
    log(f"📌 {step} · {'模拟' if simulated else ''}{name}")
    try:
        status, detail = operation()
    except (TaskError, OSError) as error:
        status = "failure"
        detail = str(error) if isinstance(error, TaskError) else "本地状态读取或写入失败"
    results[name] = (status, detail)
    log(f"{ICONS[status]} {step} · {detail}（{time.monotonic() - started:.2f} 秒）")
    return status != "failure"


def compatibility_line(now, state, sent, dry_run, expected=PEOPLE, excused=()):
    missing = [name for name in expected if name not in state["replied"] and name not in excused]
    print(f"{now:%Y-%m-%d %H:%M WIB} | replied: {state['replied'] or '-'} | "
          f"pending: {missing or '-'} | thanked: {state['thanked']} | "
          f"slot: {int(now.timestamp() // SLOT_SECONDS)} | sent: {sent} | dry_run: {dry_run}")


def dry_account(account, results, now, options):
    options = replace(options, force=False)
    simulated = dt.datetime.combine(now.date(), START, tzinfo=WIB)
    state = new_day(simulated, 0)
    api = OfflineTelegram(account)
    api.updates = [{"update_id": 0, "message": {
        "chat": {"id": account.chat}, "date": int(simulated.timestamp()),
        "from": {"id": next(iter(account.participants))},
    }}]

    def poll():
        collect_replies(api, account, state, simulated, lambda value: None, False, options, [], False)
        if state["replied"] != [PEOPLE[0]] or state["offset"] != 1:
            raise TaskError("离线回复识别验证失败")
        return "success", "离线回复识别与游标更新通过"

    def send():
        def save(value):
            pass

        def simulate(at, first_run=False):
            status, _, _ = send_attendance(
                api, account, state, at, options, PEOPLE, [], save, False, first_run=first_run
            )
            return status

        first = simulate(simulated, first_run=True)
        repeated = simulate(simulated)
        next_slot = simulated + dt.timedelta(seconds=SLOT_SECONDS)
        escalation = simulate(next_slot)
        api.updates = [{"update_id": 1, "edited_message": {
            "chat": {"id": account.chat}, "date": int(simulated.timestamp()),
            "from": {"id": next(reversed(account.participants))},
        }}]
        collect_replies(api, account, state, simulated, save, False, options, [], False)
        thanks = simulate(next_slot)
        repeated_thanks = simulate(next_slot)
        if (
            (first, repeated, escalation, thanks, repeated_thanks)
            != ("success", "alreadyComplete", "success", "success", "alreadyComplete")
            or len(api.sent) != 3 or not state["thanked"]
        ):
            raise TaskError("离线提醒、致谢或去重验证失败")
        if options.style != "classic":
            for actual, variants in zip(api.sent, (FIRST_REMINDERS, FOLLOWUP_REMINDERS, THANK_YOU_MESSAGES)):
                if actual not in [variant.format(who="Nia") for variant in variants]:
                    raise TaskError("离线多语种文案验证失败")
        elif "today, Nia?" not in api.sent[0] or "Still no reply from: Nia." not in api.sent[1]:
            raise TaskError("离线原有提醒文案验证失败")
        return "success", "离线首轮提醒、后续提醒、致谢与去重验证通过"

    if stage(results, 1, poll, simulated=True):
        stage(results, 2, send, simulated=True)
    else:
        stage(results, 2, lambda: ("skipped", "回复阶段失败"), simulated=True)
    compatibility_line(now, new_day(now, 0), False, True)


def live_account(account, results, now, options, expected):
    with local_state(account) as (saved, save):
        reset = saved is None or saved["date"] != now.date().isoformat()
        state = new_day(now, saved["offset"] if saved else 0) if reset else saved
        excused = state.get("excused", []) if options.group_commands else []
        allow_notify = notification_enabled()
        queue_status = options.group_commands and allow_notify
        if not queue_status:
            state.pop("status_update", None)
        api = Telegram(account.token)
        sent = False

        def poll():
            count = collect_replies(api, account, state, now, save, True, options, excused, queue_status)
            save(state)
            replied = sum(name in state["replied"] for name in expected)
            pending = sum(name not in state["replied"] and name not in excused for name in expected)
            return "success", (f"已核验 Telegram 更新 {count} 条，应考勤 {len(expected)} 人，"
                               f"已回复 {replied} 人，待回复 {pending} 人")

        def send():
            nonlocal sent
            current = dt.datetime.now(WIB)
            if not options.force and (current.date() != now.date() or current.time() >= END):
                return "skipped", "已超过本日考勤时段"
            if not allow_notify:
                return "skipped", "通知已关闭，已跳过群消息"
            responded = queue_status and send_status(api, account, state, expected, excused, save, True)
            sent = responded
            try:
                # Prefer upstream-style first vs follow-up based on whether a
                # reminder was already recorded today, not merely a date reset.
                first_run = state.get("last_slot", -1) < 0 and not state.get("last_sent")
                status, detail, attendance_sent = send_attendance(
                    api, account, state, now, options, expected, excused, save, True, first_run=first_run
                )
            except (TaskError, OSError) as error:
                if not responded:
                    raise
                detail = str(error) if isinstance(error, TaskError) else "本地状态读取或写入失败"
                return "failure", f"群状态回复已确认，{detail}"
            sent = responded or attendance_sent
            if responded:
                return "success", f"群状态回复已确认，{detail}"
            return status, detail

        if stage(results, 1, poll):
            stage(results, 2, send)
        else:
            stage(results, 2, lambda: ("skipped", "回复阶段失败"))
        compatibility_line(now, state, sent, False, expected, excused)


def notification_enabled():
    switch = os.getenv("QINGLONG_NOTIFY", "auto").strip().lower()
    if switch in DISABLED:
        return False
    selection = os.getenv("QINGLONG_NOTIFY_SCRIPTS")
    if selection is None:
        return switch in ENABLED
    script = Path(__file__).absolute()
    identities = {CATALOG_ID, RELEASE_FILENAME, Path(RELEASE_FILENAME).stem, f"scripts/{RELEASE_FILENAME}",
                  script.name, script.stem}
    for parent in script.parents:
        if parent.name == "scripts":
            identities.add(script.relative_to(parent).as_posix())
            identities.add(script.relative_to(parent.parent).as_posix())
            break
    return any(fnmatch.fnmatchcase(identity.lower(), selector)
               for selector in re.split(r"[,;\s]+", selection.lower()) if selector
               for identity in identities)


PY_NOTIFY = """
import importlib.util
import json
import sys
from pathlib import Path

sys.path.insert(0, sys.argv[1])
path = sys.argv[2]
if path:
    spec = importlib.util.spec_from_file_location('notify', path)
    notify = importlib.util.module_from_spec(spec)
    sys.path.insert(0, str(Path(path).parent))
    spec.loader.exec_module(notify)
else:
    if importlib.util.find_spec('notify') is None:
        sys.exit(75)
    import notify
if not callable(getattr(notify, 'send', None)):
    sys.exit(75)
sys.exit(1 if notify.send(*json.load(sys.stdin)) is False else 0)
"""

JS_NOTIFY = """
const fs = require('fs');
const notify = require(process.argv[1]);
if (typeof notify.sendNotify !== 'function') process.exit(75);
const [title, body] = JSON.parse(fs.readFileSync(0, 'utf8'));
Promise.resolve(notify.sendNotify(title, body)).then(result => {
  if (result === false) process.exitCode = 1;
}, () => { process.exitCode = 1; });
"""


def notification_body(summary):
    lines = [f"账号总数 {summary['accounts']}，成功 {summary['succeeded']}，"
             f"失败 {summary['failed']}，跳过 {summary['skippedAccounts']}。"]
    for name, counts in summary["task_details"].items():
        lines.append(f"{name}｜成功 {counts['success']}，已完成 {counts['already_complete']}，"
                     f"跳过 {counts['skipped']}，失败 {counts['failed']}。")
    if summary["configurationErrors"]:
        lines.append(f"配置错误 {summary['configurationErrors']} 项。")
    for account in summary["account_results"]:
        details = "；".join(f"{name}：{result['detail']}" for name, result in account["tasks"].items())
        lines.append(f"账号 {account['index']}｜{details}。")
    return "\n".join(lines)


def panel_api_notify(body):
    """Return None only when the panel does not provide systemNotify."""
    with open(os.devnull, "w") as sink, redirect_stdout(sink), redirect_stderr(sink):
        try:
            api = QLAPI  # The panel may inject its API into the script runtime.
        except NameError:
            try:
                api = importlib.import_module("QLAPI")
            except ModuleNotFoundError as error:
                if error.name == "QLAPI":
                    return None
                raise
        send = getattr(api, "systemNotify", None)
        if not callable(send):
            return None

        args = (TITLE, body)
        try:
            signature = inspect.signature(send)
        except (TypeError, ValueError):
            pass
        else:
            try:
                signature.bind(*args)
            except TypeError:
                args = ({"title": TITLE, "content": body},)
        result = send(*args)
        if inspect.isawaitable(result):
            async def wait_for_delivery():
                return await asyncio.wait_for(result, timeout=30)

            result = asyncio.run(wait_for_delivery())
    return "通知失败" if result is False else "调用完成"


def notify(body, dry_run):
    if not notification_enabled():
        return "已关闭"
    if dry_run:
        return "已预演"
    panel_status = panel_api_notify(body)
    if panel_status is not None:
        return panel_status
    custom = os.getenv("QINGLONG_NOTIFY_DIR", "").strip()
    directories = ([Path(custom).expanduser()] if custom else []) + [
        Path("/ql/data/scripts"), Path("/ql/scripts")
    ]
    payload = json.dumps([TITLE, body], ensure_ascii=False).encode()
    env = {key: value for key, value in os.environ.items() if key not in ACCOUNT_SECRETS}
    script_dir = str(Path(__file__).resolve().parent)
    commands = [[sys.executable, "-B", "-c", PY_NOTIFY, script_dir, ""]]
    for directory in directories:
        path = directory / "notify.py"
        if path.is_file():
            commands.append([sys.executable, "-B", "-c", PY_NOTIFY, script_dir, str(path.resolve())])
    for directory in directories:
        path = directory / "sendNotify.js"
        if path.is_file():
            commands.append(["node", "-e", JS_NOTIFY, str(path.resolve())])
    for command in commands:
        try:
            result = subprocess.run(command, input=payload, env=env, timeout=30,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError:
            continue
        except subprocess.TimeoutExpired:
            return "通知超时"
        if result.returncode != 75:
            return "调用完成" if result.returncode == 0 else "通知失败"
    return "未找到青龙通知组件"


def counters_line(counts):
    return (f"子任务 {sum(counts.values())}，成功 {counts['success']}，已完成 {counts['alreadyComplete']}，"
            f"跳过 {counts['skipped']}，失败 {counts['failure']}")


def schedule_skip(now, options, holidays):
    if now.date() in holidays:
        return "雅加达日期为公共假日或共同休假日"
    if options.force:
        return ""
    begin = dt.datetime.combine(now.date(), START, tzinfo=WIB)
    if options.early_window:
        begin -= EARLY_GRACE
    if now.weekday() >= 5 or now < begin or now.time() >= END:
        return "当前不在雅加达工作日考勤时段"
    return ""


def statistics(title, total, counts, dry_run):
    print(f"{title} · 总数：{total}")
    label = "🧪 预演通过" if dry_run else "✅ 成功"
    print(f"{label}：{counts['success']}")
    print(f"☑️ 已完成：{counts['alreadyComplete']}")
    print(f"⏭️ 跳过：{counts['skipped']}")
    print(f"❌ 失败：{counts['failure']}")


def main():
    local_start = dt.datetime.now().astimezone()
    start = local_start.astimezone(WIB)
    clock = time.monotonic()
    dry_run = enabled("HADIRIN_DRY_RUN") or enabled("DRY_RUN")
    force = enabled("FORCE")
    totals = Counter(dict.fromkeys(ICONS, 0))
    task_details = {name: dict.fromkeys(SUMMARY_KEYS.values(), 0) for name in TASKS}
    account_results = []
    passed = failed = skipped = configuration_errors = 0
    print(f"==== {TITLE} 开始 ====")
    print(f"🕒 开始时间：{local_start:%Y-%m-%d %H:%M:%S}")
    print(f"运行模式：{'断网预演' if dry_run else '强制实跑' if force else '定时实跑'}")
    rows = account_rows()
    print(f"账号数量：{len(rows)}")
    configured_at = time.monotonic()
    log("📌 阶段 0 · 读取账号和考勤设置")
    config_error = None
    skip_reason = ""
    expected = PEOPLE
    try:
        options = load_options()
        holidays, school_breaks = load_calendars()
        if not dry_run:
            skip_reason = schedule_skip(start, options, holidays)
        if any(begin <= start.date() <= end for begin, end in school_breaks):
            expected = ("Ilham",)
        if not rows:
            raise TaskError("请设置 HADIRIN_ACCOUNTS 或完整的旧版账号配置")
    except TaskError as error:
        config_error = error
        configuration_errors = int(not rows)
        log(f"❌ 阶段 0 · 配置错误：{error}（{time.monotonic() - configured_at:.2f} 秒）")
    else:
        log(f"✅ 阶段 0 · 已读取配置（{time.monotonic() - configured_at:.2f} 秒）")

    for index, account in enumerate(rows, 1):
        account_started = time.monotonic()
        results = {}
        print(f"==== 账号 {index}/{len(rows)} 开始 ====")
        error = account if isinstance(account, TaskError) else config_error
        if error:
            configuration_errors += 1
            stage(results, 1, lambda: ("failure", f"配置错误：{error}"))
            stage(results, 2, lambda: ("skipped", "账号或考勤配置无效"))
        elif skip_reason:
            stage(results, 1, lambda: ("skipped", skip_reason))
            stage(results, 2, lambda: ("skipped", "本轮无需发送群消息"))
            compatibility_line(start, new_day(start, 0), False, False, expected)
        else:
            try:
                if dry_run:
                    dry_account(account, results, start, options)
                else:
                    live_account(account, results, start, options, expected)
            except Exception as error:
                detail = str(error) if isinstance(error, TaskError) else "考勤处理异常，无法确认结果"
                if TASKS[0] not in results:
                    stage(results, 1, lambda: ("failure", detail))
                    stage(results, 2, lambda: ("skipped", "无法准备或核验考勤状态"))
                else:
                    stage(results, 2, lambda: ("failure", detail))
        counts = Counter(status for status, _ in results.values())
        account_tasks = {}
        for name, (outcome, detail) in results.items():
            key = SUMMARY_KEYS[outcome]
            task_details[name][key] += 1
            account_tasks[name] = {"status": key, "detail": detail}
        account_results.append({"index": index, "tasks": account_tasks})
        totals.update(counts)
        if counts["failure"]:
            failed += 1
        elif counts["skipped"] == len(TASKS):
            skipped += 1
        else:
            passed += 1
        log(f"账号 {index} 统计｜{counters_line(counts)}｜耗时 {time.monotonic() - account_started:.2f} 秒")
        print(f"==== 账号 {index}/{len(rows)} 完成 ====")
        if index % 10 == 0 or index == len(rows):
            log(f"📊 账号进度：{index}/{len(rows)}（{index / len(rows):.1%}）")

    exit_code = int(bool(failed or configuration_errors))
    if configuration_errors and configuration_errors == max(len(rows), 1):
        status = "configuration-error"
    elif failed:
        status = "partial-failure" if passed else "failure"
    elif skip_reason:
        status = "skipped"
    else:
        status = "dry-run" if dry_run else "success"
    summary = {
        "status": status, "mode": "dry-run" if dry_run else "live", "accounts": len(rows),
        "succeeded": passed, "failed": failed, "skippedAccounts": skipped,
        "configurationErrors": configuration_errors, "tasks": dict(totals), "exitCode": exit_code,
        "task_details": task_details, "account_results": account_results,
        "startedAt": start.isoformat(timespec="seconds"),
    }
    footer, _ = random_text(dry_run=dry_run)
    body = notification_body(summary) + "\n" + footer
    try:
        summary["notification"] = "无需通知" if status == "skipped" else notify(body, dry_run)
    except Exception:
        summary["notification"] = "通知失败"
    finish = dt.datetime.now().astimezone()
    summary["finishedAt"] = finish.astimezone(WIB).isoformat(timespec="seconds")
    summary["durationSeconds"] = round(time.monotonic() - clock, 3)
    print("📊 === 汇总统计 ===")
    statistics("任务统计", sum(totals.values()), totals, dry_run)
    statistics("账号统计", len(rows),
               {"success": passed, "alreadyComplete": 0, "skipped": skipped, "failure": failed}, dry_run)
    print(f"通知状态：{summary['notification']}")
    print(f"总耗时：{summary['durationSeconds']:.2f} 秒")
    print(f"完成时间：{finish:%Y-%m-%d %H:%M:%S}")
    labels = {"dry-run": "断网预演", "success": "实跑成功：已核验 Telegram 业务结果",
              "partial-failure": "部分账号失败", "failure": "任务失败",
              "configuration-error": "配置错误", "skipped": "本轮跳过"}
    print(f"最终状态：{labels[status]}")
    print("TASK_SUMMARY=" + json.dumps(summary, ensure_ascii=False, separators=(",", ":")))
    print(footer, flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
