import droidgui as dg

device = dg.connect()
device.launch_app('com.android.settings')
device.wait_for(package='com.android.settings', timeout=10)
print('Settings nodes found:', len(device.find_all(package='com.android.settings')))
device.disconnect()
