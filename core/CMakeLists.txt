cmake_minimum_required(VERSION 3.16)
project(balance_core CXX)

set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_EXPORT_COMPILE_COMMANDS ON)

add_library(balance_core STATIC src/balance_core.cpp src/status_light.cpp)
target_include_directories(balance_core PUBLIC src)
target_compile_options(balance_core PRIVATE -Wall -Wextra)

add_library(balance_sim STATIC sim/plant.cpp)
target_include_directories(balance_sim PUBLIC sim)
target_link_libraries(balance_sim PUBLIC balance_core)
target_compile_options(balance_sim PRIVATE -Wall -Wextra)

add_executable(core_tests tests/core_tests.cpp)
target_link_libraries(core_tests PRIVATE balance_sim)

# Prints a time series as CSV, handy for plotting a response while tuning.
add_executable(trace tests/trace.cpp)
target_link_libraries(trace PRIVATE balance_sim)

enable_testing()
add_test(NAME core_tests COMMAND core_tests)
