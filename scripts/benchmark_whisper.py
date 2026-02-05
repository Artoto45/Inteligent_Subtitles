import os
import sys
import time
import json
import numpy as np

# Suppress warnings
import warnings
warnings.filterwarnings("ignore")

try:
    import whisper
except ImportError:
    print("Error: openai-whisper not installed. Run 'pip install openai-whisper'", file=sys.stderr)
    sys.exit(1)

def benchmark_whisper_models():
    """Compara modelos Whisper en CPU"""
    models_to_test = ["tiny", "base", "small"]
    
    # Generate dummy audio if fixture doesn't exist
    test_audio = "tests/fixtures/sample_call_10s.wav"
    if not os.path.exists(test_audio):
        print(f"Generando audio de prueba dummy en {test_audio}...")
        os.makedirs(os.path.dirname(test_audio), exist_ok=True)
        # Create a simple valid wav file using soundfile or numpy if possible, 
        # or simplified approach: just tell user to provide one.
        # Ideally we use a real file.
        # Fallback: create a synthesized sine wave.
        import soundfile as sf
        samplerate = 16000
        duration = 10 # seconds
        t = np.linspace(0, duration, int(samplerate * duration))
        data = 0.5 * np.sin(2 * np.pi * 440 * t) # A440 tone
        sf.write(test_audio, data, samplerate)
    
    results = {}
    
    print(f"Iniciando Benchmark (Audio: 10s)...")
    print("-" * 60)
    print(f"{'Modelo':<10} | {'Load Time':<10} | {'Avg Latency':<12} | {'RT Factor':<10} | {'Size':<10}")
    print("-" * 60)
    
    for model_name in models_to_test:
        try:
            start_load = time.time()
            model = whisper.load_model(model_name)
            load_time = time.time() - start_load
            
            # Estimate roughly model size on disk (approx)
            # Whisper stores in ~/.cache/whisper usually.
            # We skip exact size check for speed.
            size_mb = "?"
            if model_name == "tiny": size_mb = "~75MB"
            if model_name == "base": size_mb = "~145MB"
            if model_name == "small": size_mb = "~480MB"

            # Load audio to memory to bypass ffmpeg CLI dependency if possible
            import soundfile as sf
            audio_np, rate = sf.read(test_audio)
            if rate != 16000:
                # Simple resampling if needed, but we generated at 16000
                from scipy import signal
                number_of_samples = round(len(audio_np) * float(16000) / rate)
                audio_np = signal.resample(audio_np, number_of_samples)
            
            # Ensure float32
            audio_np = audio_np.astype(np.float32)

            # Warm-up (compile)
            model.transcribe(audio_np, fp16=False) # fp16=False for CPU compatibility often needed
            
            # Benchmark (3 runs)
            times = []
            for i in range(3):
                start = time.time()
                result = model.transcribe(audio_np, language="es", fp16=False)
                elapsed = time.time() - start
                times.append(elapsed)
            
            avg_time = np.mean(times)
            real_time_factor = avg_time / 10.0  # 10s audio
            
            results[model_name] = {
                "avg_latency": round(avg_time, 2),
                "rt_factor": round(real_time_factor, 2),
                "load_time": round(load_time, 2)
            }
            
            print(f"{model_name:<10} | {load_time:<10.2f} | {avg_time:<12.2f} | {real_time_factor:<10.2f}x | {size_mb:<10}")
            
        except Exception as e:
            print(f"{model_name:<10} | FALLO: {e}")

    print("-" * 60)
    return results

if __name__ == "__main__":
    # Ensure dependencies for audio gen
    try:
        import soundfile
    except ImportError:
        import subprocess
        subprocess.check_call([sys.executable, "-m", "pip", "install", "soundfile"])
        
    benchmark_whisper_models()
