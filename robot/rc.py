from robot import RPibot
import asyncio
import time


"""
Run on RaspberryPi bot with AP mode enabled on the Pi. Will use async for the different components of controlling the movements and waiting for commands,
Will use multithreading to put Pentesting processes on a different thread.
"""

last_heartbeat = None


class RobotState:
    def __init__(self):
        # Shared sys metrics
        self.last_heartbeat = 0.0
        self.is_active = True             # Flag to safely shut down controller loop
        self.is_estop_active = False      # Flag to shut down the UDP receiver from reading new packets

class RobotUDPProtocol(asyncio.DatagramProtocol):
    def __init__(self, state: RobotState, controller: 'ButterbotController'): 
        # Pass the shared whiteboard in so this class can write to it
        self.state = state
        self.transport = None
        self.controller = controller # give network direct access to controller

    def connection_made(self, transport):
        """Called automatically when the UDP socket opens successfully."""
        self.transport = transport
        print("[Network] Listening for RC commands on port 5005...")

    def datagram_received(self, data: bytes, addr):
        """Called automatically every single time a UDP packet arrives."""
        # 1. Update the heartbeat timestamp immediately
        self.state.last_heartbeat = time.time()
        # 2. Network layer uses 'is_estop_active' for safety filtering
        if self.state.is_estop_active: 
            print("[Safety] Command ignored: Emergency Stop is ACTIVE!")
            return # Drop the packet completely
        # 3. Decode the raw bytes from your laptop (e.g., b'FORWARD' or b'X,Y')
        command = data.decode().strip()
        print(f"[Network] Received command: {command} from {addr}")
        # 4. Directly execute the command via the controller
        # Schedule execution without blocking the UDP receiver thread
        ayncio.create_task(self.controller.execute_command(command))


class ButterbotController:
    def __init__(self, state: RobotState, speed: int = 50):
        self.state = state
        self.stopping_distance = 10
        self.speed = speed
        elf.rcbot = RPibot()
        
        self.timeout_threshold = 0.5 # Timeout threshold in seconds (e.g., 0.5 seconds of packet loss triggers stop)
        
        self.commands = {
            'forward': lambda: self.rcbot.go_straight(self.speed),
            'backward': lambda: self.rcbot.go_backwards(self.speed),
            'left': lambda: self.rcbot.turn_left(self.speed),
            'right': lambda: self.rcbot.turn_right(self.speed),
            'halt': lambda: self.rcbot.stop_motors(),
            'stop': lambda: self.rcbot.stop_all()
        }
        
    async def execute_command(self, command):
        """Executes the synchronous hardware command in a separate thread to keep asyncio alive."""
        if command in self.commands:
            await asyncio.to_thread(self.commands[command]())   # asyncio.to_thread is a wrapper of threads to send blocking sync funcs to a different thread
        else:
            print(f"[Controller] Unknown command: {command}")

    async def monitor_heartbeat(self): # might be worth creating a UDP packet from the send_keys.py script that sends at reg intervals to act as a reliable heartbeat
        """Continuous background task that stops the robot if connection drops."""
        print("[Safety] Heartbeat monitor started...")
        while self.state.is_active:
            current_time = time.time()
            time_since_last_packet = current_time - self.state.last_heartbeat

            if time_since_last_packet > self.timeout_threshold:
                # Connection lost! Trigger emergency stop
                print(f"[WARN] Connection lost for {time_since_last_packet:.2f}s! Stopping motors!")
                await self.execute_command('stop')
                self.state.is_estop_active = True # Lock out new commands
            # Check heartbeat status roughly every 100 milliseconds
            await asyncio.sleep(0.1)
                
    
