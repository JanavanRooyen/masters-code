import rp
from rp_overlay import overlay
from DataStream import *

class Server(DataStream):

    def __init__(self):
        super().__init__()

        # initialise data arrays for transmission
        self.data_CH1 = np.zeros(self.samples_in_half_buffer, dtype=np.int16)
        self.data_CH2 = np.zeros(self.samples_in_half_buffer, dtype=np.int16)

        # config processes
        fpga = overlay()
        rp.rp_Init()
        self.reserve_memory()
        self.set_dec_factors()
        self.enable_DMG()
        self.enable_DMA()
        self.set_trigger_level()
        self.config_DAC_output()
        self.sock = None
        self.conn = None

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
        self.sock.bind((self.hostIP, self.port))

        # listen for connections
        self.sock.listen()
        print(">>> Socket is listening...")

        # accept connection from client
        self.conn, addr = self.sock.accept()
        print(f">>> Connected by {addr}\n")

    def reserve_memory(self):
        '''
        Reserve memory regions for ADC and DAC.
        Reserves buffers of size bytes_in_buffer for all four DAC and ADC channels.
        WARNING: requires bytes_in_buffer < 4096
        
        Parameters:
        bytes_in_buffer (int)    buffer size in bytes
        '''
        min_addr_diff = 4096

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

        # Set GEN and ACQ memory regions
        genCh1_start_address = dm_start_address
        genCh2_start_address = int(dm_start_address + min_addr_diff*2)
        acqCh1_start_address = int(dm_start_address + min_addr_diff*4)
        acqCh2_start_address = int(dm_start_address + min_addr_diff*6)

        # Reserve GEN memory
        if (rp.rp_GenAxiReserveMemory(rp.RP_CH_1, genCh1_start_address, genCh1_start_address+self.bytes_in_buffer) != rp.RP_OK):
            print(">>> Error setting address for DMG mode for OUT1")
            exit(1)
        print(f">>> Reserved memory for OUT1 Start: 0x{genCh1_start_address:x} Size: 0x{self.bytes_in_buffer:x} End: 0x{(genCh1_start_address+self.bytes_in_buffer):x}\n")

        if (rp.rp_GenAxiReserveMemory(rp.RP_CH_2, genCh2_start_address, genCh2_start_address + self.bytes_in_buffer) != rp.RP_OK):
            print(">>> Error setting address for DMG mode for OUT2")
            exit(1)
        print(f">>> Reserved memory for OUT2 Start: 0x{genCh2_start_address:x} Size: 0x{self.bytes_in_buffer:x} End: 0x{genCh2_start_address+self.bytes_in_buffer:x}\n")

        # Reserve ACQ memory (note, function asks for samples not bytes)
        if (rp.rp_AcqAxiSetBufferSamples(rp.RP_CH_1, acqCh1_start_address, self.samples_in_buffer)) != rp.RP_OK:
            print(">>> Error setting address for DMA mode for IN1")
        print(f">>> Reserved memory for IN1 Start: 0x{acqCh1_start_address:x} Size: 0x{self.bytes_in_buffer:x} End: 0x{acqCh1_start_address + self.bytes_in_buffer:x}\n")

        if (rp.rp_AcqAxiSetBufferSamples(rp.RP_CH_2, acqCh2_start_address, self.samples_in_buffer)) != rp.RP_OK:
            print(">>> Error setting address for DMA mode for IN2")
        print(f">>> Reserved memory for IN2 Start: 0x{acqCh2_start_address:x} Size: 0x{self.bytes_in_buffer:x} End: 0x{acqCh2_start_address + self.bytes_in_buffer:x}\n")

    def set_dec_factors(self):
        '''
        Set decimation factors for the DAC and ADC.

        Parameters: None
        Returns:    None
        '''

        # Set DAC decimation factor
        if (rp.rp_GenAxiSetDecimationFactor(rp.RP_CH_1, self.dec_DAC) != rp.RP_OK):
            print(">>> Error setting decimation for generator OUT1")
            exit(1)

        # Set ADC decimation factor
        if (rp.rp_AcqAxiSetDecimationFactor(self.dec_ADC) != rp.RP_OK):
            print(">>> Error setting decimation for acquisition IN1")

    def enable_DMA(self):
        '''
        Enable Deep Memory Acquisition for both channels.

        Parameters: None
        Returns:    None
        '''

        # Enable DMA on IN1
        if self.ADC_channel_status[0]:
            if (rp.rp_AcqAxiEnable(rp.RP_CH_1, True) != rp.RP_OK):
                print(">>> Error enable axi mode for IN1")
                exit(1)

        # Enable DMA on IN2
        if self.ADC_channel_status[1]:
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
        if self.DAC_channel_status[0]:
            if (rp.rp_GenAxiSetEnable(rp.RP_CH_1, True) != rp.RP_OK):
                print(">>> Error enable axi mode for OUT1")
                exit(1)

        # Enable DMG on OUT2
        if self.DAC_channel_status[1]:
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
        rp.rp_AcqSetTriggerLevel(rp.RP_T_CH_1, self.trig_lvl)
        # Specify the acquisition trigger
        rp.rp_AcqSetTriggerLevel(rp.RP_T_CH_2, self.trig_lvl)

    def start_DMG(self):
        '''
        Start DM Generation

        Parameters: None
        '''

        rp.rp_GenOutEnableSync(True)
        rp.rp_GenSynchronise()
        print(">>> DMG started")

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

    def config_DAC_output(self):
        '''
        Configure the DAC output
        '''
        
        # Define waveform
        w = max([int(self.output_frequency*self.samples_in_buffer*self.dec_DAC/125000000), 1])
        waveformSize = int(self.bytes_in_buffer / 2)            # Samples are float32 which is 4 bytes, int16 is 2 bytes
        t = np.linspace(0, 2*np.pi, waveformSize, endpoint=False, dtype=np.float32)
        x = self.output_amplitude*np.sin(w*t)

        # Configure DAC output
        rp.rp_GenSetAmplitudeAndOffsetOrigin(rp.RP_CH_1)
        rp.rp_GenAxiWriteWaveform(rp.RP_CH_1, x)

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

        print(">>> Stopping streaming. Releasing resources... \n")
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

    def stop_streaming(self):
        '''
        Stop streaming process by stopping DMA and DMG, and releasing all resources, including the socket.
        '''

        self.stop_DMA()
        self.stop_DMG()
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
        
<<<<<<< HEAD:codebase/dataStream/Server.py
        samples_until_end = self.samples_in_buffer - start_pos
        if samples_until_end >= self.samples_in_half_buffer:
            # No wraparound needed
            raw = rp.rp_AcqAxiGetDataRawDirect(rp_channel, start_pos, self.samples_in_half_buffer)
=======
        samples_until_end = self.bufferSize_samples - start_pos
        if samples_until_end >= self.halfBufferSize_samples:
            # No wraparound needed
            raw = rp.rp_AcqAxiGetDataRawDirect(rp_channel, start_pos, self.halfBufferSize_samples)
>>>>>>> ab9d4800524ff5ddc3d7a6a1edec9a048246c4b7:codebase/dataStream/utils_server.py
            return np.frombuffer(raw[1][0], dtype=np.int16)
        else:
            # Split read across boundary
            raw1 = rp.rp_AcqAxiGetDataRawDirect(rp_channel, start_pos, samples_until_end)
<<<<<<< HEAD:codebase/dataStream/Server.py
            raw2 = rp.rp_AcqAxiGetDataRawDirect(rp_channel, 0, self.samples_in_half_buffer - samples_until_end)
            part1 = np.frombuffer(raw1[1][0], dtype=np.int16)
            part2 = np.frombuffer(raw2[1][0], dtype=np.int16)
            return np.concatenate((part1, part2))
        
    def stream_data(self, packets_to_send, trig_src):
        packets_sent = 0

        if sum(self.ADC_channel_status) == 2:
            self.start_DMG()
            self.start_DMA(trig_src)

            self.wait_for_trigger()

            # same for both channels
            start_pos = rp.rp_AcqAxiGetWritePointerAtTrig(rp.RP_CH_1)[1]
            half_boundary = (start_pos + self.samples_in_half_buffer) % self.samples_in_buffer
            pStart = [start_pos, half_boundary]

            current_half = 0
            prev_half = 0

            while packets_sent < packets_to_send:
                current_pos = rp.rp_AcqAxiGetWritePointer(rp.RP_CH_1)[1]

                offset = (current_pos-start_pos) % self.samples_in_buffer

                current_half = offset > self.samples_in_half_buffer

                if prev_half != current_half:

                    self.data_CH1 = self.read_half_buffer(rp.RP_CH_1, pStart[prev_half])
                    self.data_CH2 = self.read_half_buffer(rp.RP_CH_2, pStart[prev_half])
                        
                    # send data from both channels
                    self.conn.sendall(np.concatenate((self.data_CH1, self.data_CH2)).tobytes())

                    packets_sent += 1

                    prev_half = current_half

        else:
            channels = [rp.RP_CH_1, rp.RP_CH_2]
            channel = channels[self.ADC_channel_status.index(1)]
            
            self.start_DMG()
            self.start_DMA(trig_src)

            self.wait_for_trigger()

            # same for both channels
            start_pos = rp.rp_AcqAxiGetWritePointerAtTrig(channel)[1]
            half_boundary = (start_pos + self.samples_in_half_buffer) % self.samples_in_buffer
            pStart = [start_pos, half_boundary]

            current_half = 0
            prev_half = 0

            while packets_sent < packets_to_send:
                current_pos = rp.rp_AcqAxiGetWritePointer(channel)[1]

                offset = (current_pos-start_pos) % self.samples_in_buffer

                current_half = offset > self.samples_in_half_buffer

                if prev_half != current_half:

                    self.data_CH1 = self.read_half_buffer(channel, pStart[prev_half])
                        
                    # send data from both channels
                    self.conn.sendall(self.data_CH1.tobytes())

                    packets_sent += 1

                    prev_half = current_half
=======
            raw2 = rp.rp_AcqAxiGetDataRawDirect(rp_channel, 0, self.halfBufferSize_samples - samples_until_end)
            part1 = np.frombuffer(raw1[1][0], dtype=np.int16)
            part2 = np.frombuffer(raw2[1][0], dtype=np.int16)
            return np.concatenate((part1, part2))
>>>>>>> ab9d4800524ff5ddc3d7a6a1edec9a048246c4b7:codebase/dataStream/utils_server.py
