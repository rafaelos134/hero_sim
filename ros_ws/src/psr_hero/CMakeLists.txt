cmake_minimum_required(VERSION 3.0.2)
project(psr_hero)

find_package(catkin REQUIRED COMPONENTS rospy std_msgs geometry_msgs nav_msgs sensor_msgs)
catkin_python_setup()
catkin_package()
