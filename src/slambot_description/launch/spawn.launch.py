import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import IncludeLaunchDescription
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch_ros.actions import Node
import xacro

def generate_launch_description():
    # --- 1. Find our files ---
    pkg_name = 'slambot_description'
    pkg_share = get_package_share_directory(pkg_name)
    xacro_file = os.path.join(pkg_share, 'urdf', 'slambot.urdf.xacro')

    # Convert the Xacro file into a standard URDF string
    doc = xacro.parse(open(xacro_file))
    xacro.process_doc(doc)
    robot_description_xml = doc.toxml()

    # --- 2. Create the Nodes ---
    
    # Node A: Robot State Publisher (Reads the URDF)
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{
	'robot_description': robot_description_xml, 
            'use_sim_time': True
	}]
    )

    # Node B: Start Gazebo (Loads custom world with sensors and walls)
    world_file = os.path.join(pkg_share, 'worlds', 'my_world.sdf')
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([os.path.join(
            get_package_share_directory('ros_gz_sim'), 'launch', 'gz_sim.launch.py')]),
        launch_arguments={'gz_args': f'-r {world_file}'}.items(),
    )

    # Node C: Spawn the Robot (Drops it into Gazebo)
    spawn_entity = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=['-string', robot_description_xml,
                   '-name', 'slambot',
                   '-allow_renaming', 'true',
                   '-z', '0.5'], # Spawns it 0.5 meters in the air so it drops to the floor
        output='screen'
    )
# Node D: The Bridge (Translator)
# Node D: The Bridge (Translator)
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            # 1. Driving commands
            '/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
            
            # 2. Odometry
            '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            
            # 3. LiDAR data
            '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
            
            # 4. Simulation Time
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            
            # 5. THE FIX: Listen to Gazebo's secret namespaced TF topic
            '/model/slambot/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V'
        ],
        # THE FIX: Route the secret Gazebo channel into the global ROS 2 TF hallway
        remappings=[
            ('/model/slambot/tf', '/tf')
        ],
        output='screen'
    )
	# Node E: Joint State Publisher (Tells RViz where the wheels are)
    joint_state_publisher = Node(
        package='joint_state_publisher',
        executable='joint_state_publisher',
        name='joint_state_publisher',
        parameters=[{'use_sim_time': True}]
    )
    # --- 3. Run Everything ---
    return LaunchDescription([
        robot_state_publisher,
        gazebo,
        spawn_entity,
    	bridge,
	joint_state_publisher
])
