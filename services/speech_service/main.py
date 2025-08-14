import asyncio
import grpc
import logging
from concurrent import futures
from typing import Iterator, Optional

import numpy as np
import torch
import whisper_timestamped
import os
import sys

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
# from coqui_xtts_trainer import XTTSv2 # Temporarily commented out due to package availability
from fastapi import FastAPI, UploadFile
from grpc import aio
from pydantic import BaseModel
from transformers import pipeline
import uvicorn

# Import generated gRPC code
from speech_pb2 import (
    AudioChunk, RecognitionResult, TranscriptionResponse,
    SynthesisResponse, VoiceCloneResponse, VoiceModResponse, TimeSegment
)
from speech_pb2_grpc import SpeechServiceServicer, add_SpeechServiceServicer_to_server

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SpeechService(SpeechServiceServicer):
    def __init__(self):
        self.device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
        
        # Initialize ASR model
        logger.info("Loading ASR model...")
        self.asr_model = whisper_timestamped.load_model('large-v2', device=self.device)
        
        # Initialize TTS model
        logger.info("Loading TTS model...")
        # self.tts_model = XTTSv2.from_pretrained('tts_models/multilingual/multi-dataset/xtts_v2')
        # self.tts_model.to(self.device)
        
        # Voice modification pipeline
        self.voice_mod_pipeline = pipeline('audio-to-audio', model='voice-mod-base', token=os.environ.get("HF_TOKEN"))
        
        # Store cloned voices
        self.voice_embeddings = {}
    
    async def StreamingRecognize(self, request_iterator: Iterator[AudioChunk], context) -> Iterator[RecognitionResult]:
        audio_buffer = []
        sample_rate = None
        
        async for chunk in request_iterator:
            if sample_rate is None:
                sample_rate = chunk.sample_rate
            audio_buffer.append(np.frombuffer(chunk.audio_data, dtype=np.float32))
            
            # Process accumulated audio when buffer reaches threshold
            if len(audio_buffer) * len(chunk.audio_data) >= sample_rate * 2:  # 2 seconds
                audio = np.concatenate(audio_buffer)
                result = await self._process_audio(audio, sample_rate)
                audio_buffer = []
                
                yield RecognitionResult(
                    text=result['text'],
                    is_final=True,
                    confidence=result.get('confidence', 0.0),
                    segments=[self._create_segment(s) for s in result.get('segments', [])]
                )
    
    async def TranscribeAudio(self, request, context) -> TranscriptionResponse:
        audio = np.frombuffer(request.audio_data, dtype=np.float32)
        result = await self._process_audio(audio, request.sample_rate)
        
        return TranscriptionResponse(
            text=result['text'],
            segments=[self._create_segment(s) for s in result.get('segments', [])],
            confidence=result.get('confidence', 0.0)
        )
    
    async def SynthesizeSpeech(self, request, context) -> SynthesisResponse:
        try:
            voice_id = request.voice_id
            voice_settings = request.voice_settings
            
            # Apply voice settings
            # self.tts_model.set_voice_settings(
            #     speed=voice_settings.speed,
            #     pitch=voice_settings.pitch,
            #     energy=voice_settings.energy,
            #     stability=voice_settings.stability,
            #     similarity_boost=voice_settings.similarity_boost
            # )
            
            # Generate speech
            audio = await self._generate_speech(
                text=request.text,
                voice_id=voice_id
            )
            
            return SynthesisResponse(
                audio_data=audio.tobytes(),
                sample_rate=22050  # XTTSv2 default
            )
            
        except Exception as e:
            logger.error(f"Speech synthesis failed: {str(e)}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return SynthesisResponse()
    
    async def StreamSynthesis(self, request, context) -> Iterator[AudioChunk]:
        try:
            audio = await self._generate_speech(
                text=request.text,
                voice_id=request.voice_id
            )
            
            # Stream in chunks
            chunk_size = 4096  # Adjust based on needs
            for i in range(0, len(audio), chunk_size):
                yield AudioChunk(
                    audio_data=audio[i:i+chunk_size].tobytes(),
                    sample_rate=22050
                )
                
        except Exception as e:
            logger.error(f"Streaming synthesis failed: {str(e)}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return
    
    async def CloneVoice(self, request, context) -> VoiceCloneResponse:
        try:
            audio = np.frombuffer(request.reference_audio, dtype=np.float32)
            speaker_name = request.speaker_name
            
            # Generate voice embedding
            voice_embedding = await self._generate_voice_embedding(audio)
            voice_id = f"clone_{speaker_name}_{len(self.voice_embeddings)}"
            
            # Store embedding
            self.voice_embeddings[voice_id] = voice_embedding
            
            return VoiceCloneResponse(
                voice_id=voice_id,
                speaker_name=speaker_name
            )
            
        except Exception as e:
            logger.error(f"Voice cloning failed: {str(e)}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return VoiceCloneResponse()
    
    async def ModifyVoice(self, request, context) -> VoiceModResponse:
        try:
            audio = np.frombuffer(request.input_audio, dtype=np.float32)
            settings = request.mod_settings
            
            # Apply voice modification
            modified = await self._modify_voice(
                audio,
                settings.pitch,
                settings.speed,
                settings.energy
            )
            
            return VoiceModResponse(
                modified_audio=modified.tobytes(),
                sample_rate=request.sample_rate
            )
            
        except Exception as e:
            logger.error(f"Voice modification failed: {str(e)}")
            context.set_code(grpc.StatusCode.INTERNAL)
            context.set_details(str(e))
            return VoiceModResponse()
    
    async def _process_audio(self, audio: np.ndarray, sample_rate: int) -> dict:
        """Process audio using Whisper model with timestamps"""
        result = await asyncio.to_thread(
            whisper_timestamped.transcribe,
            self.asr_model,
            audio,
            sample_rate=sample_rate
        )
        return result
    
    async def _generate_speech(self, text: str, voice_id: Optional[str] = None) -> np.ndarray:
        """Generate speech using XTTSv2"""
        voice_embedding = self.voice_embeddings.get(voice_id)
        return await asyncio.to_thread(
            # self.tts_model.synthesize,
            text,
            voice_embedding=voice_embedding
        )
    
    async def _generate_voice_embedding(self, audio: np.ndarray) -> np.ndarray:
        """Generate voice embedding for cloning"""
        return await asyncio.to_thread(
            # self.tts_model.extract_voice_embedding,
            audio
        )
    
    async def _modify_voice(self, audio: np.ndarray, pitch: float, speed: float, energy: float) -> np.ndarray:
        """Apply voice modification effects"""
        return await asyncio.to_thread(
            self.voice_mod_pipeline,
            audio,
            pitch=pitch,
            speed=speed,
            energy=energy
        )
    
    @staticmethod
    def _create_segment(segment: dict) -> TimeSegment:
        """Create TimeSegment from Whisper segment"""
        return TimeSegment(
            start_time=segment['start'],
            end_time=segment['end'],
            text=segment['text']
        )

async def serve():
    server = aio.server(futures.ThreadPoolExecutor(max_workers=10))
    service = SpeechService()
    add_SpeechServiceServicer_to_server(service, server)
    
    # Start gRPC server
    server.add_insecure_port('[::]:50051')
    logger.info("Starting gRPC server on port 50051")
    await server.start()
    
    # Start FastAPI server for REST endpoints
    app = FastAPI()

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    config = uvicorn.Config(app, host="0.0.0.0", port=50052, log_level="info")
    http_server = uvicorn.Server(config)
    
    # Run both servers
    await asyncio.gather(
        server.wait_for_termination(),
        http_server.serve()
    )

if __name__ == '__main__':
    asyncio.run(serve())