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

    # AIS
    aisIP: str
    ais_dbname: str
    ais_user: str
    ais_pwrd: str

    # Chirp
    bandwidth: float=0
    derive_sweep_time: bool = None
    sweep_time: float = None
    blind_range: float = None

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
        self._print_derived_values()

    def _validate(self):
        if self.output_amplitude > 1:
            raise ValueError("Output amplitude cannot be more than 1V")

        if self.output_type == "chirp":
            if self.sweep_time is None:
                raise ValueError("sweep_time must be provided for chirp output")
            # if self.sweep_time < 0.00033 or self.sweep_time > 0.0622:
            #     raise ValueError("Sweep time is out of bounds (0.33ms to 62.5ms)")

    def _compute_streaming(self):
        if self.chunk_time > self.streaming_time:
            print("Warning: Chunk time is longer than streaming time. Chunks will be set to streaming time.")

        self.chunk_length = (125e6 / self.dec_ADC) * self.chunk_time
        self.total_samples_per_channel = (125e6 / self.dec_ADC) * self.streaming_time

        self.total_samples_per_channel = (125e6/self.dec_ADC)*self.streaming_time
        if self.total_samples_per_channel%self.samples_in_ADC_half_buffer != 0:
            self.packets_to_send = self.total_samples_per_channel//self.samples_in_ADC_half_buffer + 1
        else:
            self.packets_to_send = self.total_samples_per_channel//self.samples_in_ADC_half_buffer

    def _compute_memory(self):
        if self.output_type == "chirp":
            # ------- DAC ---------
            possible_sizes = 2**np.arange(10, 17)
            approx_blind_freq = 127.256e3 # approximation for frequency at which blind range ends
            range_res = 3e8/(2*self.bandwidth)

            if self.derive_sweep_time:
                required_size = int((125e6/self.dec_DAC)/(approx_blind_freq*range_res/self.blind_range))
            else:
                required_size = int(self.sweep_time*125e6/self.dec_DAC)
                
            if required_size > possible_sizes[-1]:
                self.samples_in_DAC_buffer = int(possible_sizes[-1])
            else:
                self.samples_in_DAC_buffer = int(possible_sizes[np.argmax(possible_sizes>required_size)])

            self.bytes_in_DAC_buffer = int(self.samples_in_DAC_buffer*2)
            
            self.sweep_time = self.samples_in_DAC_buffer*self.dec_DAC/125e6
            self.blind_range = approx_blind_freq*range_res*self.samples_in_DAC_buffer*self.dec_DAC/125e6

            # ------- ADC ---------
            mem = 268435456 # entire memory capacity (bytes)
            # log2 of the max possible samples in ADC half buffer
            max_samples_in_ADC_half_buffer_log2 = int((mem - 2*self.bytes_in_DAC_buffer-4*4096)//2).bit_length()-1-2

            # create array of possible sizes, meeting all criteria (power of 2, bytes>=128 and samples in half buffer multiple of samples in sweep)
            possible_sizes = 2**np.arange(5, max_samples_in_ADC_half_buffer_log2)
            N_sweep = self.samples_in_DAC_buffer/self.dec_ADC 
            possible_sizes = possible_sizes[possible_sizes%N_sweep == 0]

            # # assign values
            N = self.bytes_in_ADC_buffer//4
            print(f"Desired ADC half buffer size in samples: {N}")
            print(f"Possible sizes in samples: {possible_sizes}")
            self.samples_in_ADC_half_buffer = int(possible_sizes[np.argmax(possible_sizes>=N)])
            self.samples_in_ADC_buffer = 2*self.samples_in_ADC_half_buffer
            self.bytes_in_ADC_half_buffer = self.samples_in_ADC_buffer
            self.bytes_in_ADC_buffer = 2*self.bytes_in_ADC_half_buffer
        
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

    def _print_derived_values(self):
        print("════════════════════════════════════════════════════════════")
        print("Derived Values")
        print("────────────────────────────────────────────────────────────")
        print("---Memory---")
        print(f"Samples in DAC buffer: {self.samples_in_DAC_buffer}")
        print(f"Samples in ADC buffer: {self.samples_in_ADC_buffer}")
        print("\n---Chirp---")
        print(f"Sweep time: {self.sweep_time*10**6:.2f}\u03BCs")
        print(f"Blind range approximation: {self.blind_range/1000:.2f}km")
        print("════════════════════════════════════════════════════════════")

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
            derive_sweep_time = bool(chirp.get("derive_sweep_time")),
            sweep_time=chirp.get("sweep_time"),
            blind_range = chirp.get("blind_range"),
            # Streaming
            streaming_time=v["streaming"]["streaming_time_seconds"],
            chunk_time=v["file_manager"]["chunk_time_seconds"],
            # Socket
            hostIP=v["socket"]["IP"],
            port = v["socket"]["port"],
            # Memory
            bytes_in_ADC_buffer=v["memory"]["ADC_buffer_size_bytes"],
            #AIS
            aisIP = v["ais"]["IP"],
            ais_dbname = v["ais"]["dbname"],
            ais_user = v["ais"]["user"],
            ais_pwrd = v["ais"]["password"]
        )
    