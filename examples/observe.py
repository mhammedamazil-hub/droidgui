import droidgui as dg

device = dg.connect()
print(device.serial, device.size(), device.orientation())
device.screenshot('screen.png')
print('Visible nodes:', len(device.nodes()))
device.disconnect()
