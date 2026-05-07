from dataclasses import dataclass, field, asdict
from pathlib import Path
import json
import numpy as np

@dataclass
class StreamConfig:
    
    ######################
    # Raw Values (from json)
    ######################

    # ADC
    dec_ADC: int
    ADC_channel_status: list
    trig_lvl: float

    # DAC
    dec_DAC: int
    DAC_channel_status: list
    centre_frequency: float
    output_amplitude: float
    output_type: str

    # Streaming Manager
    streaming_time: float
    chunk_time: float

    # Socket
    hostIP: str
    port: int

    # Memory
    bytes_in_ADC_buffer: int

    # Chirp
    bandwidth: float=0
    sweep_time: float = None

    # Derived values
    chunk_length: float = field(init=False)
    total_samples_per_channel: int = field(init=False)
    bytes_in_ADC_half_buffer: int = field(init=False)
    samples_in_ADC_buffer: int = field(init=False)
    samples_in_ADC_half_buffer: int = field(init=False)
    bytes_in_DAC_buffer: int = field(init=False)
    samples_in_DAC_buffer: int = field(init=False)
    packets_to_send: int = field(init=False)

    def __post_init__(self):
        self._validate()
        self._compute_memory()
        self._compute_streaming()

    def _validate(self):
        if self.output_amplitude > 1:
            raise ValueError("Output amplitude cannot be more than 1V")

        if self.output_type == "chirp":
            if self.sweep_time is None:
                raise ValueError("sweep_time must be provided for chirp output")
            # if self.sweep_time < 0.00033 or self.sweep_time > 0.0622:
            #     raise ValueError("Sweep time is out of bounds (0.33ms to 62.5ms)")

    def _compute_streaming(self):
        self.chunk_length = (125e6 / self.dec_ADC) * self.chunk_time
        self.total_samples_per_channel = (125e6 / self.dec_ADC) * self.streaming_time

        self.total_samples_per_channel = (125*10**6/self.dec_ADC)*self.streaming_time
        if self.total_samples_per_channel%self.samples_in_ADC_half_buffer != 0:
            self.packets_to_send = self.total_samples_per_channel//self.samples_in_ADC_half_buffer + 1
        else:
            self.packets_to_send = self.total_samples_per_channel//self.samples_in_ADC_half_buffer

    def _compute_memory(self):
        if self.output_type == "chirp":
            # ------- DAC ---------
            # N = int(self.sweep_time*125e6/self.dec_DAC) # required number of float32 samples for DAC buffer
            
            # possible_sizes = 2**np.arange(16,24)
            
            # self.samples_in_DAC_buffer = int(possible_sizes[np.argmax(possible_sizes>N)])
            # self.bytes_in_DAC_buffer = self.samples_in_DAC_buffer*2
            # self.sweep_time = self.samples_in_DAC_buffer/125e6
            
            N = 2**15 # corresponds to sweep time 262us
            self.samples_in_DAC_buffer = N
            self.bytes_in_DAC_buffer = self.samples_in_DAC_buffer*2
            self.sweep_time = self.samples_in_DAC_buffer/125e6

            # ------- ADC ---------
            # hardcoded for now; if DAC = 2**15 samples, results in ADC = 4096 bytes in total and 
            # half buffer samples is a multiple of samples in chirp (for streaming)
            self.samples_in_ADC_half_buffer = (self.samples_in_DAC_buffer//self.dec_ADC)*2
            self.samples_in_ADC_buffer = self.samples_in_ADC_half_buffer*2
            self.bytes_in_ADC_half_buffer = self.samples_in_ADC_buffer
            self.bytes_in_ADC_buffer = 2*self.bytes_in_ADC_half_buffer

            # mem = 268435456 # entire memory capacity (bytes)
            # # log2 of the max possible samples in ADC half buffer
            # max_samples_in_ADC_half_buffer_log2 = ((mem - 2*self.bytes_in_DAC_buffer-4*4096)//2).bit_length()-1-2
            
            # # create array of possible sizes, meeting all criteria (power of 2, bytes>4096 and samples in half buffer multiple of samples in sweep)
            # possible_sizes = 2**np.arange(10, max_samples_in_ADC_half_buffer_log2)
            # N_sweep = self.samples_in_DAC_buffer/self.dec_ADC 
            # possible_sizes = possible_sizes[possible_sizes%N_sweep == 0]

            # # assign values
            # N = self.bytes_in_ADC_buffer//4
            # self.samples_in_ADC_half_buffer = int(possible_sizes[np.argmax(possible_sizes>=N)])
            # self.samples_in_ADC_buffer = 2*self.samples_in_ADC_half_buffer
            # self.bytes_in_ADC_half_buffer = self.samples_in_ADC_buffer
            # self.bytes_in_ADC_buffer = 2*self.bytes_in_ADC_half_buffer
        
        else:

            # ------ ADC ------
            if self.bytes_in_ADC_buffer & (self.bytes_in_ADC_buffer - 1) != 0:
                print("Warning: ADC buffer size must be a power of 2. Rounding...")
                self.bytes_in_ADC_buffer = max([1 << (self.bytes_in_ADC_buffer-1).bit_length(), 4096])
            elif self.bytes_in_ADC_buffer < 4096:
                print("Warning: ADC buffer size must be at least 4096 bytes. Rounding...")
                self.bytes_in_ADC_buffer = 4096
            elif self.bytes_in_ADC_buffer%128 != 0:
                print("Warning: ADC buffer size must be a multiple of 128 bytes. Rounding...")
                self.bytes_in_ADC_buffer = int(self.bytes_in_ADC_buffer + 128-(self.bytes_in_ADC_buffer%128))
                print(f"New ADC buffer size: {self.bytes_in_ADC_buffer} bytes")

            self.bytes_in_ADC_half_buffer = self.bytes_in_ADC_buffer//2
            self.samples_in_ADC_buffer = self.bytes_in_ADC_half_buffer
            self.samples_in_ADC_half_buffer = self.samples_in_ADC_buffer//2

            # ------ DAC ------
            self.samples_in_DAC_buffer = self.samples_in_ADC_buffer
            self.bytes_in_DAC_buffer = self.samples_in_DAC_buffer*2

    @classmethod
    def from_json(cls, path: Path = None):
        if path is None:
            path = (Path(__file__).parent / "streaming_config.json").resolve()
        with open(path) as f:
            v = json.load(f)
        
        chirp = v.get("chirp", {})

        return cls(
            # ADC
            dec_ADC=v["ADC"]["adc_decimation"],
            ADC_channel_status=[v["ADC"]["channel_state_1"], v["ADC"]["channel_state_2"]],
            trig_lvl=v["ADC"]["trigger_level"],
            # DAC
            dec_DAC=v["DAC"]["dac_decimation"],
            DAC_channel_status=[v["DAC"]["channel_state_1"], v["DAC"]["channel_state_2"]],
            centre_frequency=v["DAC"]["centre_frequency"],
            output_amplitude=v["DAC"]["output_amplitude"],
            output_type=v["DAC"]["output_type"],
            # Chirp
            bandwidth=chirp.get("bandwidth", 0),
            sweep_time=chirp.get("sweep_time"),
            # Streaming
            streaming_time=v["streaming"]["streaming_time_seconds"],
            chunk_time=v["file_manager"]["chunk_time_seconds"],
            # Socket
            hostIP=v["socket"]["IP"],
            port = v["socket"]["port"],
            # Memory
            bytes_in_ADC_buffer=v["memory"]["ADC_buffer_size_bytes"]
        )
    
wait = True