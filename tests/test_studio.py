"""Pruebas locales de Video Lab: python -m unittest discover -s tests."""
import json
import tempfile
import unittest
from pathlib import Path

import cv2
import numpy as np

import effects  # registro
from core.datamosh_real import MODES, datamosh_file, video_info
from core.exporter import export_video
from core.formats import deinterlace, dimensions, reframe
from core.params import Context
from core.pipeline import REGISTRY, Chain
from core.presets import build_preset
from core.source import VideoSource
from core.utils import ffmpeg_exe
from ui.studio import decode_chain, encode_chain


class StudioTest(unittest.TestCase):
    def test_aspect(self):
        self.assertEqual(dimensions(1440,1080,0,"Original",4/3),(1920,1080))
        self.assertEqual(dimensions(1920,1080,0,"4:3"),(1440,1080))
        img = np.full((360,640,3),155,np.uint8)
        fit = reframe(img,0,"4:3","Ajustar")
        self.assertEqual(fit.shape,(360,480,3))
        self.assertFalse(fit[0].any())
        self.assertTrue((reframe(img,0,"4:3","Recortar")==155).all())

    def test_fields(self):
        img = np.zeros((101,180,3),np.uint8)
        img[1::2] = 255
        self.assertFalse(deinterlace(img,"Superior")[2:-2].any())
        self.assertTrue((deinterlace(img,"Inferior")[2:-2]==255).all())

    def test_memories(self):
        chain = Chain()
        for cls in REGISTRY.values():
            chain.add(cls())
        state = encode_chain(chain)
        restored = Chain()
        restored.effects = decode_chain(json.loads(json.dumps(state)))
        self.assertEqual(encode_chain(restored),state)

    def test_keys(self):
        e = REGISTRY["Pantalla CRT"]()
        ctx = Context()
        e.params["hz"].keys = [(0,50.),(120,80.)]
        ctx.frame_index = 60
        self.assertAlmostEqual(e.value("hz",ctx),65)
        ctx.source_index = 12
        self.assertAlmostEqual(e.value("hz",ctx),53)
        e.reset_params()
        self.assertFalse(e.params["hz"].keys)

    def test_presets(self):
        for name in ["CRT · Cámara 60 Hz","Cinta · VHS nocturno","Datamosh · Ruptura",
                     "Touch · Órbita","Touch · Enjambre","Touch · Cultivo","Touch · Topografía",
                     "CRT · PAL sincronizado","Cinta · Rebobinado"]:
            with self.subTest(name=name):
                ctx = Context()
                e = build_preset(name)[0]
                for i,state in enumerate(("play","pause","rewind","ff")):
                    ctx.time,ctx.frame_index,ctx.transport = i/30,i,state
                    img = np.zeros((108,192,3),np.uint8)
                    cv2.circle(img,(60+i*5,50),21,(255,127,60),-1)
                    out = e.process(img,ctx)
                    self.assertEqual(out.shape,img.shape)
                    self.assertEqual(out.dtype,np.uint8)

    @unittest.skipUnless(ffmpeg_exe(),"Requiere FFmpeg")
    def test_video(self):
        with tempfile.TemporaryDirectory() as folder:
            src = str(Path(folder)/"source.avi")
            writer = cv2.VideoWriter(src,cv2.VideoWriter_fourcc(*"MJPG"),25,(320,180))
            self.assertTrue(writer.isOpened())
            for i in range(50):
                img = np.zeros((180,320,3),np.uint8)
                cv2.circle(img,(45+4*i,90),35,(30,185,255),-1)
                writer.write(img)
            writer.release()
            for ext in ("avi","m2t","mp4"):
                target = str(Path(folder)/("out."+ext))
                export_video(src,target,Chain(),Context(),0,aspect="4:3",fit="Recortar")
                self.assertEqual(video_info(target)[1:],(50,240,180))
                player = VideoSource()
                try:
                    self.assertTrue(player.open_file(target))
                    for idx in (25,49,4):
                        player.seek(idx)
                        self.assertTrue(player.read()[0])
                finally:
                    player.close()
            for mode,n in zip(MODES,(46,53,99,46)):
                datamosh_file([src,src],target,mode,gop_seconds=.4,repeat_times=[0],repeat_count=4)
                self.assertEqual(video_info(target)[1],n)
