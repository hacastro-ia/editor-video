"""Pruebas del montaje visual y de los cambios de referencia."""
import json
from dataclasses import asdict
from pathlib import Path
import tempfile
import threading
import unittest

import cv2
import numpy as np

from core.mosh_studio import (Clip, Recipe, STUDIO, LOOKS, legacy_encoder, ffmpeg_exe,
                              plan, project, render, video_info)


class MoshTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.root = Path(self.folder.name)
        self.clips = []
        for num in range(2):
            p = self.root/f"{num}.avi"
            writer = cv2.VideoWriter(str(p),cv2.VideoWriter_fourcc(*"MJPG"),25,(320,240))
            self.assertTrue(writer.isOpened())
            for i in range(60):
                a = np.zeros((240,320,3),np.uint8)
                cv2.circle(a,(30+i*4,48),20,(120,220,255*num),-1)
                writer.write(a)
            writer.release()
            self.clips.append(Clip.open(p))
        self.clips[0].remove_i = False
        self.clips[0].donor = True

    def test_edit(self):
        c = self.clips[1]
        c.start = 10
        c.end = 16
        c.edits = {12:"cut",14:"bloom",15:"key"}
        r = Recipe(mode=STUDIO,count=2)
        ids,_ = plan(c,1,r,"IPPIPIP",[10]*7)
        self.assertEqual(ids,[1,4,4,4,5,6])
        saved = {"recipe":asdict(r),"clips":[asdict(x) for x in self.clips]}
        self.assertEqual(project(json.loads(json.dumps(saved))),(self.clips,r))

    def test_presets(self):
        for mode in LOOKS:
            with self.subTest(mode=mode):
                r = Recipe(mode=mode,gop=10)
                kinds = "IPPPPPPPPP"*6
                x = plan(self.clips[0],0,r,kinds,list(range(60)))
                y = plan(self.clips[0],0,r,kinds,list(range(60)))
                self.assertEqual(x,y)
                self.assertEqual(x[0][0],0)
                self.assertTrue(all(0<=i<60 for i in x[0]))

    def test_safe_output(self):
        with self.assertRaises(ValueError):
            render(self.clips,Recipe(),self.clips[0].path)
        path = self.root/"old.mp4"
        path.write_bytes(b"untouched")
        stop = threading.Event()
        stop.set()
        with self.assertRaises(InterruptedError):
            render(self.clips,Recipe(),path,cancel=stop)
        self.assertEqual(path.read_bytes(),b"untouched")

    @unittest.skipUnless(legacy_encoder().is_file() and ffmpeg_exe(),"Requiere Studio 1.0 y FFmpeg")
    def test_xvid(self):
        dst = self.root/"out.mp4"
        r = Recipe(mode=STUDIO,gop=100,legacy=True)
        stats = render(self.clips,r,dst)
        self.assertEqual(stats,[(2,0,3),(60,0,60),(60,1,59)])
        self.assertEqual(video_info(str(dst)),(25,122,320,240))
        self.clips[1].start = 10
        self.clips[1].end = 19
        # Al cortar en mitad de un grupo, el primer P sigue siendo movimiento.
        self.assertEqual(render(self.clips,r,dst)[-1],(10,0,10))


    def test_transition_reference_and_preset(self):
        c = self.clips[1]
        c.start,c.end = 10,29
        c.transition,c.span = "Arrastre",6
        c.effect,c.look,c.opacity = "Bloom","Touch · Órbita",40
        r = Recipe(mode=STUDIO,count=2)
        self.assertEqual(c.keys(),{16})
        ids,changes = plan(c,1,r,"IPPIPPIPPP",[4]*10)
        self.assertEqual(changes[:7],["cut","keep","keep","cut","bloom","keep","key"])
        self.assertIn(6,ids)
        self.assertNotIn(3,ids)
        saved = {"recipe":asdict(r),"clips":[asdict(x) for x in self.clips]}
        self.assertEqual(project(json.loads(json.dumps(saved))),(self.clips,r))
        c.transition = "Corte limpio"
        self.assertEqual(c.keys(),{10})
        c.transition,c.span = "Estallido",0
        self.assertEqual(c.keys(),set())
        self.assertEqual(plan(c,1,r,"IPPP",[4]*4)[1][1],"bloom")

    @unittest.skipUnless(ffmpeg_exe(),"Requiere FFmpeg")
    def test_mix(self):
        a,b = self.clips
        a.end,b.start,b.end = 7,10,27
        b.transition,b.span = "Disolver RGB",6
        b.effect,b.look,b.opacity = "Fluid","Touch · Órbita",60
        dst = self.root/"mix.mp4"
        stats = render(self.clips,Recipe(mode="Combine"),dst)
        self.assertEqual(stats,[(8,0,8),(18,1,17)])
        self.assertEqual(video_info(str(dst))[1],25)
