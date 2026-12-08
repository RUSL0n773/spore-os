cmake_minimum_required(VERSION 3.16)

project(SporTerminal VERSION 0.1.0 LANGUAGES CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(Qt6 REQUIRED COMPONENTS Widgets Svg)
find_package(PkgConfig REQUIRED)

pkg_check_modules(QTERMWIDGET REQUIRED
    IMPORTED_TARGET qtermwidget6
)

add_executable(spor-terminal
    src/main.cpp
)

target_link_libraries(spor-terminal PRIVATE
    Qt6::Widgets
    Qt6::Svg
    PkgConfig::QTERMWIDGET
)