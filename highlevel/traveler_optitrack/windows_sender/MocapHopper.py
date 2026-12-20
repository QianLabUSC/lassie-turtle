#Copyright © 2018 Naturalpoint
#
#Licensed under the Apache License, Version 2.0 (the "License");
#you may not use this file except in compliance with the License.
#You may obtain a copy of the License at
#
#http://www.apache.org/licenses/LICENSE-2.0
#
#Unless required by applicable law or agreed to in writing, software
#distributed under the License is distributed on an "AS IS" BASIS,
#WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
#See the License for the specific language governing permissions and
#limitations under the License.


# OptiTrack NatNet direct depacketization sample for Python 3.x
#
# Uses the Python NatNetClient.py library to establish a connection (by creating a NatNetClient),
# and receive data via a NatNet connection and decode it using the NatNetClient library.

import socket
import time
#########################udp
import pickle
from NatNetClient import NatNetClient
import numpy as np
import time
import struct

last = time.time()
num_frames = 0

#########################udp
client_socket = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
PORT = 8000
server_address = ('192.168.10.18', PORT)
# msg = "hello"
#########################udp

# In the hopper case, what we care about is the single marker representing the hopper's position.
# We will print its position as it arrives from the NatNet stream.
# This is a callback function that gets connected to the NatNet client and called once per mocap frame.
def receiveNewFrame( frameNumber, markerSetCount, unlabeledMarkersCount, rigidBodyCount, skeletonCount,
                    labeledMarkerCount, timecode, timecodeSub, timestamp, isRecording, trackedModelsChanged ):
    print( "Received frame", frameNumber )
    print(labeledMarkerCount)
    pass

# for the c++ receiver
def receiveUnlabeledMarker(pos):
    global last
    global num_frames
    # we only care about the first and second marker
    # the one with the higher y value is the hopper body position
    # the one with the lower y value is the foot position
    # first make sure we have at least two markers
    if pos.shape[0] < 2:
        return
    # then make sure each marker has 3 values
    if pos.shape[1] != 3:
        return
    if pos[0, 1] > pos[1, 1]:
        # id 0 is body, id 1 is foot
        body_pos = [pos[0, 0], pos[0, 1], pos[0, 2]]
        foot_pos = [pos[1, 0], pos[1, 1], pos[1, 2]]
    else:
        # id 1 is body, id 0 is foot
        body_pos = [pos[1, 0], pos[1, 1], pos[1, 2]]
        foot_pos = [pos[0, 0], pos[0, 1], pos[0, 2]]
    data = struct.pack('ffffff', body_pos[0], body_pos[1], body_pos[2], foot_pos[0], foot_pos[1], foot_pos[2])
    client_socket.sendto(data, server_address)
    num_frames += 1
    curr = time.time()
    if curr > last + 1.0:
        print(
            f"Body marker: x={body_pos[0]:.4f}, y={body_pos[1]:.4f}, z={body_pos[2]:.4f}\n"
            f"Foot marker: x={foot_pos[0]:.4f}, y={foot_pos[1]:.4f}, z={foot_pos[2]:.4f}\n"
            f"Frame rate: {num_frames:.1f} Hz"
            "---------------------"
        )
        last = curr
        num_frames = 0

"""
# for the python receiver
def receiveUnlabeledMarker(idx, pos):
    # pos is a tuple (x, y, z)
    data = np.array([idx, pos[0], pos[1], pos[2]], dtype=float)
    msg = pickle.dumps(data)
    print("Unlabeled marker:", data)
    client_socket.sendto(msg, server_address)
"""

def fromStringArrayToFloatArray(stringArray):
  array = [float(s) for s in stringArray[1:-1].split(' ')]
  return np.array(array)

# This is a callback function that gets connected to the NatNet client. It is called once per rigid body per frame
def receiveRigidBodyFrame( id, position, rotation ):
    # current = time.time()
    data = np.append(rotation, position)
    data = np.append(id, data)
    msg = pickle.dumps(data)
    print(data)
    client_socket.sendto(msg, server_address)

# This will create a new NatNet client
streamingClient = NatNetClient()

# Configure the streaming client to call our rigid body handler on the emulator to send data out.
# streamingClient.newFrameListener = receiveNewFrame

# in hopper case, we don't need rigid body data at this time
streamingClient.rigidBodyListener = receiveRigidBodyFrame

# what we need is the marker
# streamingClient.unlabeledMarkerListener = receiveUnlabeledMarker

# Start up the streaming client now that the callbacks are set up.
# This will run perpetually, and operate on a separate thread.
streamingClient.run()
