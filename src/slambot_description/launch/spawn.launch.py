import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, OpaqueFunction
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration
from launch_ros.actions import Node
import xacro

def launch_setup(context, *args, **kwargs):
    # Ensure hardware acceleration and display backend on WSLg only
    if os.path.exists('/dev/dxg') or 'WSL_DISTRO_NAME' in os.environ:
        os.environ.setdefault('GALLIUM_DRIVER', 'd3d12')
        os.environ.setdefault('MESA_D3D12_DEFAULT_ADAPTER_NAME', 'NVIDIA')
        os.environ.setdefault('QT_QPA_PLATFORM', 'xcb')

    pkg_name = 'slambot_description'
    pkg_share = get_package_share_directory(pkg_name)
    xacro_file = os.path.join(pkg_share, 'urdf', 'slambot.urdf.xacro')
    world_file = os.path.join(pkg_share, 'worlds', 'my_world.sdf')

    # Convert the Xacro file into a standard URDF string
    doc = xacro.parse(open(xacro_file))
    xacro.process_doc(doc)
    robot_description_xml = doc.toxml()

    gui = LaunchConfiguration('gui').perform(context).lower()
    use_sim_time = LaunchConfiguration('use_sim_time').perform(context).lower() in ['true', '1']
    gz_args = f'-r {world_file}' if gui in ['true', '1'] else f'-s -r {world_file}'

    # Node A: Robot State Publisher
    robot_state_publisher = Node(
        package='robot_state_publisher',
        executable='robot_state_publisher',
        parameters=[{
            'robot_description': robot_description_xml,
            'use_sim_time': use_sim_time
        }],
        output='screen'
    )

    # Node B: Gazebo Simulation (GUI or Headless Server)
    gazebo = IncludeLaunchDescription(
        PythonLaunchDescriptionSource([
            os.path.join(get_package_share_directory('ros_gz_sim'), 'launch', 'gz_sim.launch.py')
        ]),
        launch_arguments={'gz_args': gz_args}.items()
    )

    # Node C: Spawn the Robot (base_footprint sits at z=0, so spawn at z=0.001 to avoid underground interpenetration)
    spawn_entity = Node(
        package='ros_gz_sim',
        executable='create',
        arguments=[
            '-string', robot_description_xml,
            '-name', 'slambot',
            '-allow_renaming', 'true',
            '-z', '0.001'
        ],
        output='screen'
    )

    # Node D: ROS <-> Gazebo Bridge
    bridge = Node(
        package='ros_gz_bridge',
        executable='parameter_bridge',
        arguments=[
            '/cmd_vel@geometry_msgs/msg/Twist]gz.msgs.Twist',
            '/odom@nav_msgs/msg/Odometry[gz.msgs.Odometry',
            '/scan@sensor_msgs/msg/LaserScan[gz.msgs.LaserScan',
            '/clock@rosgraph_msgs/msg/Clock[gz.msgs.Clock',
            '/model/slambot/tf@tf2_msgs/msg/TFMessage[gz.msgs.Pose_V',
            '/joint_states@sensor_msgs/msg/JointState[gz.msgs.Model'
        ],
        remappings=[
            ('/model/slambot/tf', '/tf')
        ],
        output='screen'
    )

    return [
        robot_state_publisher,
        gazebo,
        spawn_entity,
        bridge
    ]

def generate_launch_description():
    return LaunchDescription([
        DeclareLaunchArgument(
            'gui',
            default_value='true',
            description='Whether to launch Gazebo GUI (true) or headless (false)'
        ),
        DeclareLaunchArgument(
            'use_sim_time',
            default_value='true',
            description='Use simulation (Gazebo) clock if true'
        ),
        OpaqueFunction(function=launch_setup)
    ])
