import os
from ament_index_python.packages import get_package_share_directory
from launch import LaunchDescription
from launch.actions import DeclareLaunchArgument, IncludeLaunchDescription, TimerAction
from launch.conditions import IfCondition
from launch.launch_description_sources import PythonLaunchDescriptionSource
from launch.substitutions import LaunchConfiguration, PythonExpression
from launch_ros.actions import Node

def generate_launch_description():
    # ~/.ros/fastdds.xml (UDPv4-only, no SHM) drops large Nav2 LoadComposableNodes
    # and lifecycle service messages; unset it for this launch so all Nav2 nodes come up.
    os.environ.pop('FASTRTPS_DEFAULT_PROFILES_FILE', None)

    # Guarantee GPU hardware acceleration and stable WSLg backend on WSL
    if os.path.exists('/dev/dxg') or 'WSL_DISTRO_NAME' in os.environ:
        os.environ.setdefault('GALLIUM_DRIVER', 'd3d12')
        os.environ.setdefault('MESA_D3D12_DEFAULT_ADAPTER_NAME', 'NVIDIA')
        os.environ.setdefault('QT_QPA_PLATFORM', 'xcb')

    slambot_brain_dir = get_package_share_directory('slambot_brain')
    slambot_desc_dir = get_package_share_directory('slambot_description')
    nav2_bringup_dir = get_package_share_directory('nav2_bringup')

    # Default file paths
    default_map = os.path.join(slambot_brain_dir, 'maps', 'slambot_arena.yaml')
    default_params = os.path.join(slambot_brain_dir, 'config', 'nav2_params.yaml')
    custom_rviz = os.path.join(slambot_brain_dir, 'config', 'slambot_nav.rviz')
    default_rviz_config = custom_rviz if os.path.exists(custom_rviz) else os.path.join(nav2_bringup_dir, 'rviz', 'nav2_default_view.rviz')

    # Launch Configurations
    gui = LaunchConfiguration('gui')
    use_sim_time = LaunchConfiguration('use_sim_time')
    map_yaml_file = LaunchConfiguration('map')
    params_file = LaunchConfiguration('params_file')
    slam = LaunchConfiguration('slam')
    start_rviz = LaunchConfiguration('rviz')

    # Declare Launch Arguments
    declare_gui_cmd = DeclareLaunchArgument(
        'gui',
        default_value='true',
        description='Whether to launch Gazebo 3D GUI (set false for headless)'
    )

    declare_use_sim_time_cmd = DeclareLaunchArgument(
        'use_sim_time',
        default_value='true',
        description='Use simulation clock if true'
    )

    declare_map_cmd = DeclareLaunchArgument(
        'map',
        default_value=default_map,
        description='Full path to map yaml file to load'
    )

    declare_params_file_cmd = DeclareLaunchArgument(
        'params_file',
        default_value=default_params,
        description='Full path to the ROS 2 parameters file for Nav2'
    )

    declare_slam_cmd = DeclareLaunchArgument(
        'slam',
        default_value='False',
        description='Whether to run SLAM (slam_toolbox) instead of static map localization'
    )

    declare_rviz_cmd = DeclareLaunchArgument(
        'rviz',
        default_value='true',
        description='Whether to start RViz2'
    )

    # 1. Spawn Robot in Gazebo Sim
    spawn_robot_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(slambot_desc_dir, 'launch', 'spawn.launch.py')
        ),
        launch_arguments={
            'gui': gui,
            'use_sim_time': use_sim_time
        }.items()
    )

    # nav2_bringup evaluates `slam` directly in PythonExpression, so normalize to 'True'/'False'
    slam_py_bool = PythonExpression([
        "'True' if '", slam, "'.lower() in ['true', '1', 'yes'] else 'False'"
    ])

    # 2. Nav2 Bringup Stack (delayed so Gazebo, /clock, /scan, and /tf initialize first)
    nav2_bringup_cmd = IncludeLaunchDescription(
        PythonLaunchDescriptionSource(
            os.path.join(nav2_bringup_dir, 'launch', 'bringup_launch.py')
        ),
        launch_arguments={
            'map': map_yaml_file,
            'slam': slam_py_bool,
            'use_sim_time': use_sim_time,
            'params_file': params_file,
            'autostart': 'true'
        }.items()
    )

    delayed_nav2_cmd = TimerAction(
        period=3.0,
        actions=[nav2_bringup_cmd]
    )

    # 3. RViz2 Node (TimerAction delays startup so TF and Map are ready before RViz opens)
    rviz_node = Node(
        condition=IfCondition(start_rviz),
        package='rviz2',
        executable='rviz2',
        name='rviz2',
        arguments=['-d', default_rviz_config],
        parameters=[{'use_sim_time': use_sim_time}],
        output='screen'
    )

    delayed_rviz_cmd = TimerAction(
        period=6.0,
        actions=[rviz_node]
    )

    ld = LaunchDescription()
    ld.add_action(declare_gui_cmd)
    ld.add_action(declare_use_sim_time_cmd)
    ld.add_action(declare_map_cmd)
    ld.add_action(declare_params_file_cmd)
    ld.add_action(declare_slam_cmd)
    ld.add_action(declare_rviz_cmd)

    ld.add_action(spawn_robot_cmd)
    ld.add_action(delayed_nav2_cmd)
    ld.add_action(delayed_rviz_cmd)

    return ld
