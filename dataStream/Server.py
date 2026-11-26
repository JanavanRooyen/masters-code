import rp
from rp_overlay import overlay
from utils import *
from time import perf_counter
from StreamConfig import *
import socket

class Server():

    def __init__(self, config: StreamConfig):
        '''
        Create instance of Server object.
        Loads variables from json and applies to relevant hardware to enable DMA and DMG.
        '''

        self.config = config
        
        # initalise placeholder variables
        self.sock = None
        self.conn = None
        self.output_signal = None

        # config processes
        fpga = overlay()
        rp.rp_Init()
        self.reserve_memory()
        self.set_dec_factors()
        # self.enable_DMG()
        # self.enable_DMA()
        self.set_trigger_level()
        # self.config_DAC_output()

    def create_socket(self):
        '''
        Create a socket bound to the provided IP and port, and then accept a connecting client.

        Parameters:
        IP (str)    Host IP address
        PORT (int)  Host port to listen on
        
        Return:
        sock (?)    Socket object
        conn (?)    Connection object
        '''
        # create socket
        try: 
            self.sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM) 
            print (">>> Socket successfully created")
        except socket.error as err: 
            print (">>> Socket creation failed with error %s" %(err))

        # allow reuse of addresses
        self.sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)

        # bind socket to network interface
        self.sock.bind((self.config.hostIP, self.config.port))

        # listen for connections
        self.sock.listen()

    def accept_client_connection(self):
        # accept connection from client
        print(f">>> Waiting for client connection")
        self.conn, addr = self.sock.accept()
        print(f">>> Connected by {addr}\n")

    def reserve_memory(self):
        '''
        Reserve memory regions for ADC and DAC.
        WARNING: requires bytes_in_ADC_buffer < 4096
        
        Parameters:
        bytes_in_ADC_buffer (int)    buffer size in bytes
        '''
        min_addr_diff = 4096

        ###########################
        # Assess available memory
        ###########################

        # Determine available memory region
        memory = rp.rp_AcqAxiGetMemoryRegion()

        # Confirm reserved memory can be accessed
        if (memory[0] != rp.RP_OK):
            print(">>> Error accessing reserved memory")
            exit(1)

        # Print reserved memory region
        dm_start_address = memory[1]
        dm_size = memory[2]
        print(f">>> Reserved memory Start: 0x{dm_start_address:x} Size: 0x{dm_size:x} ({dm_size} bytes)\n")

        ###########################
        # Determine Addresses
        ###########################

        # ----- ACQ Memory -----
        acqCh1_start_address = dm_start_address
        acqCh2_start_address = round_up_to_mul(dm_start_address + self.config.bytes_in_ADC_buffer, min_addr_diff)

       # ----- GEN Memory -----
        genCh1_start_address = round_up_to_mul(acqCh2_start_address + self.config.bytes_in_ADC_buffer, min_addr_diff)
        genCh2_start_address = round_up_to_mul(genCh1_start_address + self.config.bytes_in_DAC_buffer, min_addr_diff)

        # if self.config.bytes_in_DAC_buffer%4096 == 0:
        #     genCh2_start_address = int(genCh1_start_address + self.config.bytes_in_DAC_buffer)
        # else:
        #     genCh2_start_address = int(genCh1_start_address + self.config.bytes_in_DAC_buffer + min_addr_diff-(self.config.bytes_in_DAC_buffer%min_addr_diff))
    
        ###########################
        # Reserve Memory
        ###########################

        # ----- ACQ Memory -----
        # Reserve ACQ memory (note, function asks for samples not bytes)
        if (rp.rp_AcqAxiSetBufferSamples(rp.RP_CH_1, acqCh1_start_address, self.config.samples_in_ADC_buffer)) != rp.RP_OK:
            print(">>> Error setting address for DMA mode for IN1")
        print(f">>> Reserved memory for IN1 Start: 0x{acqCh1_start_address:x} Size: 0x{self.config.bytes_in_ADC_buffer:x} End: 0x{acqCh1_start_address + self.config.bytes_in_ADC_buffer:x}\n")

        if (rp.rp_AcqAxiSetBufferSamples(rp.RP_CH_2, acqCh2_start_address, self.config.samples_in_ADC_buffer)) != rp.RP_OK:
            print(">>> Error setting address for DMA mode for IN2")
        print(f">>> Reserved memory for IN2 Start: 0x{acqCh2_start_address:x} Size: 0x{self.config.bytes_in_ADC_buffer:x} End: 0x{acqCh2_start_address + self.config.bytes_in_ADC_buffer:x}\n")


        # ----- GEN Memory -----
        if (rp.rp_GenAxiReserveMemory(rp.RP_CH_1, genCh1_start_address, genCh1_start_address+self.config.bytes_in_DAC_buffer) != rp.RP_OK):
            print(">>> Error setting address for DMG mode for OUT1")
            exit(1)
        print(f">>> Reserved memory for OUT1 Start: 0x{genCh1_start_address:x} Size: 0x{self.config.bytes_in_DAC_buffer:x} End: 0x{(genCh1_start_address+self.config.bytes_in_DAC_buffer):x}\n")

        if (rp.rp_GenAxiReserveMemory(rp.RP_CH_2, genCh2_start_address, genCh2_start_address + self.config.bytes_in_DAC_buffer) != rp.RP_OK):
            print(">>> Error setting address for DMG mode for OUT2")
            exit(1)
        print(f">>> Reserved memory for OUT2 Start: 0x{genCh2_start_address:x} Size: 0x{self.config.bytes_in_DAC_buffer:x} End: 0x{genCh2_start_address+self.config.bytes_in_DAC_buffer:x}\n")

    def set_dec_factors(self):
        '''
        Set decimation factors for the DAC and ADC.

        Parameters: None
        Returns:    None
        '''

        # Set DAC decimation factor
        if (rp.rp_GenAxiSetDecimationFactor(rp.RP_CH_1, self.config.dec_DAC) != rp.RP_OK):
            print(">>> Error setting decimation for generator OUT1")
            exit(1)

        # Set ADC decimation factor
        if (rp.rp_AcqAxiSetDecimationFactor(self.config.dec_ADC) != rp.RP_OK):
            print(">>> Error setting decimation for acquisition IN1")

    def enable_DMA(self):
        '''
        Enable Deep Memory Acquisition for both channels.

        Parameters: None
        Returns:    None
        '''

        # Enable DMA on IN1
        if self.config.ADC_channel_status[0]:
            if (rp.rp_AcqAxiEnable(rp.RP_CH_1, True) != rp.RP_OK):
                print(">>> Error enable axi mode for IN1")
                exit(1)

        # Enable DMA on IN2
        if self.config.ADC_channel_status[1]:
            if (rp.rp_AcqAxiEnable(rp.RP_CH_2, True) != rp.RP_OK):
                print(">>> Error enable axi mode for IN2")
                exit(1)

    def enable_DMG(self):
        '''
        Enable Deep Memory Generation for both channels.

        Parameters: None
        Returns:    None
        '''

        # Enable DMG mode for OUT1
        if self.config.DAC_channel_status[0]:
            if (rp.rp_GenAxiSetEnable(rp.RP_CH_1, True) != rp.RP_OK):
                print(">>> Error enable axi mode for OUT1")
                exit(1)

        # Enable DMG on OUT2
        if self.config.DAC_channel_status[1]:
            if (rp.rp_GenAxiSetEnable(rp.RP_CH_2, True) != rp.RP_OK):
                print(">>> Error enable axi mode for OUT2")
                exit(1)

    def set_trigger_level(self):
        '''
        Set the aquisition trigger level

        Parameters:
        trig_lvl (int)  Trigger level (volts?)
        '''

        # Specify the acquisition trigger
        rp.rp_AcqSetTriggerLevel(rp.RP_T_CH_1, self.config.trig_lvl)
        # Specify the acquisition trigger
        rp.rp_AcqSetTriggerLevel(rp.RP_T_CH_2, self.config.trig_lvl)

    def start_DMG_sync(self):
        '''
        Start DM Generation

        Parameters: None
        '''

        self.config_DAC_output()
        rp.rp_GenOutEnableSync(True)
        rp.rp_GenSynchronise()
        print(">>> DMG started")


    def start_DMG_async(self, delay):
        rp.rp_GenTriggerSource(rp.RP_CH_1, rp.RP_GEN_TRIG_SRC_INTERNAL)
        rp.rp_GenOutEnableSync(True)
        print(">>> Starting DMG asynchronously...")
        rp.rp_GenTriggerOnly(rp.RP_CH_1)
        
        t1 = perf_counter()
        end = perf_counter() + delay
        while perf_counter() < end:
            pass
        t2 = perf_counter()

        rp.rp_GenTriggerOnly(rp.RP_CH_2)
        print(">>> DMG started")
        print(f"Delay estimate: {(t2-t1)*1e6} us")


    def start_DMA(self, trig_src):
        '''
        Start DM Acquisition

        Parameters:
        trig_src (obj)  rp object trigger source. Values: RP_TRIG_SRC_DISABLED, RP_TRIG_SRC_NOW, RP_TRIG_SRC_CHA_PE, RP_TRIG_SRC_CHA_NE, RP_TRIG_SRC_CHB_PE, RP_TRIG_SRC_CHB_NE, RP_TRIG_SRC_EXT_PE, RP_TRIG_SRC_EXT_NE, RP_TRIG_SRC_AWG_PE, RP_TRIG_SRC_AWG_NE
        '''
        

        # Start the DMA acquisition
        rp.rp_AcqStart()
        print(">>> ACQ Started\n")

        # enable continuous acquisition
        rp.rp_AcqSetArmKeep(True)

        # Specify trigger source
        rp.rp_AcqSetTriggerSrc(trig_src)

    # def define_chirp(self):
    #     '''
    #     Define the transmit chirp.
    #     Chirp is stored in self.output_signal.

    #     Parameters: None
    #     Returns:
    #     chirp (Numpy)  chirp array
    #     '''

    #     fstart = self.config.centre_frequency-self.config.bandwidth/2
    #     chirp_rate = self.config.bandwidth/self.config.sweep_time
    #     t = np.linspace(0, self.config.sweep_time, int(self.config.samples_in_DAC_buffer), endpoint=False, dtype=np.float32)
    #     phase = 2*np.pi*(fstart*t + 0.5*chirp_rate*t**2)
    #     self.output_signal = self.config.output_amplitude*np.sin(phase)
    #     return self.output_signal


    # OLD! Was found to limit sweep time because writing all at once created a memory failure
    # def define_chirp(self):
    #     '''
    #     Define the transmit chirp.
    #     Phase is computed in float64 from the integer sample index and wrapped
    #     to [0, 1) cycles before sin(); cast to float32 only for the DAC write.
    #     StreamConfig guarantees sweep_time = N*dec_DAC/125e6 and fc*T = integer.
    #     '''
    #     fs_dac = 125e6 / self.config.dec_DAC
    #     N = int(self.config.samples_in_DAC_buffer)
    #     T = N / fs_dac
    #     fstart = self.config.centre_frequency - self.config.bandwidth/2
    #     k = self.config.bandwidth / T                       # chirp rate (Hz/s)

    #     n = np.arange(N, dtype=np.float64)
    #     cycles = (fstart/fs_dac)*n + (k/(2*fs_dac**2))*n**2  # phase in cycles
    #     cycles -= np.floor(cycles)                           # wrap before scaling

    #     # sanity check: phase at n = N must close to an integer number of cycles
    #     end = (fstart/fs_dac)*N + (k/(2*fs_dac**2))*N**2
    #     if abs(end - round(end)) > 1e-6:
    #         print(f">>> Warning: chirp not phase-continuous ({end % 1:.3e} cycles)")

    #     self.output_signal = (self.config.output_amplitude
    #                         * np.sin(2*np.pi*cycles)).astype(np.float32)
    #     return self.output_signal

    def chirp_coefficients(self):
        '''
        Return (N, a, b) for the chirp phase in cycles: phase(n) = a*n + b*n^2.
        StreamConfig guarantees sweep_time = N*dec_DAC/125e6 and fc*T = integer.
        '''
        fs_dac = 125e6 / self.config.dec_DAC
        N = int(self.config.samples_in_DAC_buffer)
        T = N / fs_dac
        fstart = self.config.centre_frequency - self.config.bandwidth/2
        k = self.config.bandwidth / T                       # chirp rate (Hz/s)
        a = fstart / fs_dac                                 # cycles per sample
        b = k / (2 * fs_dac**2)                             # cycles per sample^2

        # sanity check: phase at n = N must close to an integer number of cycles
        end = a*N + b*N**2
        if abs(end - round(end)) > 1e-6:
            print(f">>> Warning: chirp not phase-continuous ({end % 1:.3e} cycles)")
        return N, a, b

    def chirp_chunk(self, a, b, start, stop):
        '''
        Generate chirp samples [start, stop) as float32 volts.
        Phase is computed in float64 and wrapped to [0, 1) cycles before sin().
        '''
        n = np.arange(start, stop, dtype=np.float64)
        c = a*n + b*n*n
        c -= np.floor(c)
        return (self.config.output_amplitude * np.sin(2*np.pi*c)).astype(np.float32)

    def config_DAC_output(self, chunk=1 << 20):
        '''
        Configure the DAC output.
        Chirps are generated and written to DAC memory in chunks, so peak RAM use is
        ~chunk samples regardless of sweep length (full waveform is never held in Python).
        '''
        channels = [ch for ch, on in zip([rp.RP_CH_1, rp.RP_CH_2], self.config.DAC_channel_status) if on]
        for ch in channels:
            rp.rp_GenSetAmplitudeAndOffsetOrigin(ch)

        if self.config.output_type == "chirp":
            N, a, b = self.chirp_coefficients()
            for start in range(0, N, chunk):
                stop = min(start + chunk, N)
                block = self.chirp_chunk(a, b, start, stop)
                for ch in channels:
                    if rp.rp_GenAxiWriteWaveformOffset(ch, start, block) != rp.RP_OK:
                        print(f">>> Error writing DAC waveform (channel {ch}, offset {start})")
                        exit(1)

        elif self.config.output_type == "tone":
            if self.output_signal is None:
                self.define_tone()
            for ch in channels:
                rp.rp_GenAxiWriteWaveform(ch, self.output_signal)

    # OLD: defined waveform in chunks but still wrote to buffer in one go
    # def define_chirp(self, chunk=1 << 20):
    #     '''
    #     Define the transmit chirp, generated in chunks to limit peak memory.
    #     Phase is computed in float64 from the integer sample index and wrapped
    #     to [0, 1) cycles before sin(); output stored as float32 for the DAC write.
    #     '''
    #     fs_dac = 125e6 / self.config.dec_DAC
    #     N = int(self.config.samples_in_DAC_buffer)
    #     T = N / fs_dac
    #     fstart = self.config.centre_frequency - self.config.bandwidth/2
    #     k = self.config.bandwidth / T                       # chirp rate (Hz/s)
    #     a = fstart / fs_dac                                 # cycles per sample
    #     b = k / (2 * fs_dac**2)                             # cycles per sample^2

    #     out = np.empty(N, dtype=np.float32)
    #     for s in range(0, N, chunk):
    #         n = np.arange(s, min(s + chunk, N), dtype=np.float64)
    #         c = a*n + b*n*n
    #         c -= np.floor(c)
    #         out[s:s + n.size] = np.sin(2*np.pi*c)
    #     out *= self.config.output_amplitude

    #     # sanity check: phase at n = N must close to an integer number of cycles
    #     end = a*N + b*N**2
    #     if abs(end - round(end)) > 1e-6:
    #         print(f">>> Warning: chirp not phase-continuous ({end % 1:.3e} cycles)")

    #     self.output_signal = out
    #     return self.output_signal
    
    def define_tone(self):
        '''
        Define the transmit, single-frequency signal.
        Signal is stored in self.output_signal.

        Parameters: None
        Returns:
        chirp (np arr)  chirp array
        '''

        # Define waveform
        w = max([int(self.config.centre_frequency*self.config.samples_in_DAC_buffer*self.config.dec_DAC/125000000), 1])
        waveformSize = int(self.config.samples_in_DAC_buffer)            # Samples are float32 which is 4 bytes, int16 is 2 bytes
        t = np.linspace(0, 2*np.pi, waveformSize, endpoint=False, dtype=np.float32)
        self.output_signal = self.config.output_amplitude*np.sin(w*t)
        return self.output_signal

    # old: prior to writing to buffer in chunks
    # def config_DAC_output(self):
    #     '''
    #     Configure the DAC output
    #     '''
    #     # Define chirp
    #     if self.output_signal is None:
    #         if self.config.output_type == "chirp":
    #             self.define_chirp()
    #         elif self.config.output_type == "tone":
    #             self.define_tone()


    #     # Configure DAC output for OUT1
    #     if self.config.DAC_channel_status[0]:
    #         rp.rp_GenSetAmplitudeAndOffsetOrigin(rp.RP_CH_1)
    #         rp.rp_GenAxiWriteWaveform(rp.RP_CH_1, self.output_signal)

    #     # Configure DAC output for OUT2
    #     if self.config.DAC_channel_status[1]:
    #         rp.rp_GenSetAmplitudeAndOffsetOrigin(rp.RP_CH_2)
    #         rp.rp_GenAxiWriteWaveform(rp.RP_CH_2, self.output_signal)
        

    def stop_DMA(self):
        '''
        Stop DM Acquisition
        
        Parameters: None
        Return:     None
        '''

        # Stop the acquisition
        rp.rp_AcqStop()
        # print(">>> DMA stopped")

    def wait_for_trigger(self):
        '''
        Wait for the acquisition trigger.

        Parameters: None
        Returns:    None
        '''

        print(">>> Waiting for trigger...")

        # obtain current trigger state
        trig_state = rp.rp_AcqGetTriggerState()[1]

        # wait until trigger state returns TRIGGERED
        while trig_state != rp.RP_TRIG_STATE_TRIGGERED:
            trig_state = rp.rp_AcqGetTriggerState()[1]

        print("\n>>> Streaming data...")

    def stop_DMG(self):
        '''
        Stop DM Generation
        
        Parameters: None
        Return:     None
        '''

        rp.rp_GenReset()
        # print(">>> DMG stopped")

    def release_resources(self):
        '''
        Release Red Pitaya resources
        
        Parameters: None
        Returns:    None
        '''

        print(">>> Releasing resources... \n")
        rp.rp_AcqAxiEnable(rp.RP_CH_1, False)
        rp.rp_AcqAxiEnable(rp.RP_CH_2, False)
        rp.rp_GenAxiSetEnable(rp.RP_CH_1, False)
        rp.rp_GenAxiSetEnable(rp.RP_CH_2, False)

        rp.rp_Release()

    def close_socket(self):
        '''
        Close socket

        Parameters:
        sock (obj)  Socket object

        Returns:    None
        '''

        self.sock.close()
        # print(">>> Socket closed.")
    
    def close_connection(self):
        '''
        Close socket connection, whilst keeping socket open
        '''
        self.conn.close()

    def stop_streaming(self):
        '''
        Stop streaming process by stopping DMA and DMG
        '''
        self.stop_DMA()
        self.stop_DMG()
    
    def shutdown(self):
        '''
        Stop streaming, release resources and close socket
        '''
        self.stop_streaming()
        self.release_resources()
        self.close_socket()
    
    def read_half_buffer(self, rp_channel, start_pos):
        '''
        Read a half buffer from the circular buffer, handling wraparound.

        Parameters:
        rp_channel (object)     rp ADC channel object to read data from
        start_pos (int)         index of circular buffer to start reading from

        Returns:
        (np array)              data read from buffer
        '''
        
        samples_until_end = self.config.samples_in_ADC_buffer - start_pos
        if samples_until_end >= self.config.samples_in_ADC_half_buffer:
            # No wraparound needed
            raw = rp.rp_AcqAxiGetDataRawDirect(rp_channel, start_pos, self.config.samples_in_ADC_half_buffer)
            return np.frombuffer(raw[1][0], dtype=np.int16)
        else:
            # Split read across boundary
            raw1 = rp.rp_AcqAxiGetDataRawDirect(rp_channel, start_pos, samples_until_end)
            raw2 = rp.rp_AcqAxiGetDataRawDirect(rp_channel, 0, self.config.samples_in_ADC_half_buffer - samples_until_end)
            part1 = np.frombuffer(raw1[1][0], dtype=np.int16)
            part2 = np.frombuffer(raw2[1][0], dtype=np.int16)
            return np.concatenate((part1, part2))
        

    # TODO CLEAN THIS UP! (ideally deal with 1 or 2 channels more elegantly)
    # Old stream_DMA()
    # def stream_DMA(self):
        '''
        Start DMA, and continously stream ADC data to client until the specified number of packets has been sent.

        Parameters:
        self.config.packets_to_send (int)   limit on packets to send while streaming
        trig_src (rp obj)       rp object trigger source. Values: RP_TRIG_SRC_DISABLED, RP_TRIG_SRC_NOW, RP_TRIG_SRC_CHA_PE, RP_TRIG_SRC_CHA_NE, RP_TRIG_SRC_CHB_PE, RP_TRIG_SRC_CHB_NE, RP_TRIG_SRC_EXT_PE, RP_TRIG_SRC_EXT_NE, RP_TRIG_SRC_AWG_PE, RP_TRIG_SRC_AWG_NE
        '''

        if self.sock is None:
            print("Error: no socket connection.")
            return

        packets_sent = 0

        if sum(self.config.ADC_channel_status) == 2:
            interleaved_data = np.zeros(self.config.samples_in_ADC_buffer, dtype=np.int16)

            # same for both channels
            start_pos = rp.rp_AcqAxiGetWritePointerAtTrig(rp.RP_CH_1)[1]
            half_boundary = (start_pos + self.config.samples_in_ADC_half_buffer) % self.config.samples_in_ADC_buffer
            pStart = [start_pos, half_boundary]

            current_half = 0
            prev_half = 0

            while packets_sent < self.config.packets_to_send:
                current_pos = rp.rp_AcqAxiGetWritePointer(rp.RP_CH_1)[1]

                offset = (current_pos-start_pos) % self.config.samples_in_ADC_buffer

                current_half = offset > self.config.samples_in_ADC_half_buffer

                if prev_half != current_half:

                    self.data_CH1 = self.read_half_buffer(rp.RP_CH_1, pStart[prev_half])
                    self.data_CH2 = self.read_half_buffer(rp.RP_CH_2, pStart[prev_half])
                        
                    interleaved_data[0::2] = self.data_CH1
                    interleaved_data[1::2] = self.data_CH2
                    # send data from both channels
                    self.conn.sendall(interleaved_data)
                
                    
                    packets_sent += 1

                    prev_half = current_half

        else:
            channels = [rp.RP_CH_1, rp.RP_CH_2]
            channel = channels[self.config.ADC_channel_status.index(1)]

            # same for both channels
            start_pos = rp.rp_AcqAxiGetWritePointerAtTrig(channel)[1]
            half_boundary = (start_pos + self.config.samples_in_ADC_half_buffer) % self.config.samples_in_ADC_buffer
            pStart = [start_pos, half_boundary]

            current_half = 0
            prev_half = 0

            while packets_sent < self.config.packets_to_send:
                current_pos = rp.rp_AcqAxiGetWritePointer(channel)[1]

                offset = (current_pos-start_pos) % self.config.samples_in_ADC_buffer

                current_half = offset > self.config.samples_in_ADC_half_buffer

                if prev_half != current_half:

                    self.data_CH1 = self.read_half_buffer(channel, pStart[prev_half])
                        
                    # send data from both channels
                    self.conn.sendall(self.data_CH1)

                    packets_sent += 1

                    prev_half = current_half

        print("Streaming completed")

    # new stream_DMA
    def stream_DMA(self):
        '''
        Continuously stream ADC data to the client until packets_to_send half-buffers have been sent.
        One packet = one half-buffer per active channel (interleaved if both channels are active).

        Records per-packet read/send times and detects:
          - overwritten reads: write pointer already back in the half just read when the read finished
          - skipped halves:    gap between detected half-boundary crossings > 1.5 half-buffer periods
        A summary is printed when streaming completes.
        '''

        if self.conn is None:
            print("Error: no client connection.")
            return

        cfg = self.config
        N = cfg.samples_in_ADC_buffer
        H = cfg.samples_in_ADC_half_buffer
        n_packets = int(cfg.packets_to_send)

        channels = [ch for ch, on in zip([rp.RP_CH_1, rp.RP_CH_2], cfg.ADC_channel_status) if on]
        ref_ch = channels[0]
        n_ch = len(channels)
        interleaved = np.zeros(2*H, dtype=np.int16) if n_ch == 2 else None

        # timing budget
        T_half = H * cfg.dec_ADC / 125e6
        packet_bytes = n_ch * 2 * H

        # statistics
        t_read = np.zeros(n_packets)
        t_send = np.zeros(n_packets)
        overwritten = 0
        skipped = 0
        t_first_flip = None
        t_prev_flip = None

        # half-buffer start positions (same for both channels)
        start_pos = rp.rp_AcqAxiGetWritePointerAtTrig(ref_ch)[1]
        pStart = [start_pos, (start_pos + H) % N]

        prev_half = 0
        packets_sent = 0

        while packets_sent < n_packets:
            current_pos = rp.rp_AcqAxiGetWritePointer(ref_ch)[1]
            current_half = ((current_pos - start_pos) % N) > H

            if current_half == prev_half:
                continue

            # ----- half-boundary crossed -----
            t0 = perf_counter()
            if t_first_flip is None:
                t_first_flip = t0
            elif t0 - t_prev_flip > 1.5 * T_half:
                skipped += int(round((t0 - t_prev_flip) / T_half)) - 1
            t_prev_flip = t0

            # read
            data = [self.read_half_buffer(ch, pStart[prev_half]) for ch in channels]
            t1 = perf_counter()

            # was the half we just read already being overwritten?
            pos_after = rp.rp_AcqAxiGetWritePointer(ref_ch)[1]
            if (((pos_after - start_pos) % N) > H) == prev_half:
                overwritten += 1

            # send
            if n_ch == 2:
                interleaved[0::2] = data[0]
                interleaved[1::2] = data[1]
                self.conn.sendall(interleaved)
            else:
                self.conn.sendall(data[0])
            t2 = perf_counter()

            t_read[packets_sent] = t1 - t0
            t_send[packets_sent] = t2 - t1
            packets_sent += 1
            prev_half = current_half

        t_end = perf_counter()
        print("Streaming completed")
        self.print_stream_stats(t_read, t_send, T_half, packet_bytes, H,
                                t_end - t_first_flip, overwritten, skipped)

    def print_stream_stats(self, t_read, t_send, T_half, packet_bytes, H, elapsed, overwritten, skipped):
        '''
        Print a summary of streaming performance.
        '''
        n = len(t_read)
        busy = (t_read + t_send) / T_half
        required_rate = packet_bytes / T_half / 1e6
        achieved_rate = n * packet_bytes / elapsed / 1e6 if elapsed > 0 else float('nan')

        print("════════════════════════════════════════════════════════════")
        print("Streaming Stats")
        print("────────────────────────────────────────────────────────────")
        print(f"Decimation:            {self.config.dec_ADC}  ({125e6/self.config.dec_ADC/1e6:.3f} MS/s)")
        print(f"Half-buffer:           {H} samples, {packet_bytes} bytes/packet, period {T_half*1e3:.3f} ms")
        print(f"Packets sent:          {n} in {elapsed:.2f} s")
        print(f"Data rate:             {achieved_rate:.2f} MB/s achieved, {required_rate:.2f} MB/s required")
        print(f"Read time  (ms):       mean {t_read.mean()*1e3:.3f}  max {t_read.max()*1e3:.3f}")
        print(f"Send time  (ms):       mean {t_send.mean()*1e3:.3f}  max {t_send.max()*1e3:.3f}")
        print(f"Loop busy (% period):  mean {busy.mean()*100:.1f}  p99 {np.percentile(busy, 99)*100:.1f}  max {busy.max()*100:.1f}")
        print(f"Packets over budget:   {int(np.sum(busy > 1))}")
        print(f"Overwritten reads:     {overwritten}")
        print(f"Skipped half-buffers:  {skipped}")
        print("════════════════════════════════════════════════════════════")