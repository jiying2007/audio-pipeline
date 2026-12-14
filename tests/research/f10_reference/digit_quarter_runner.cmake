cmake_minimum_required(VERSION 3.16)
# Use the unchanged measurement method with only the executable pins replaced.
set(source "${CMAKE_CURRENT_LIST_DIR}/../../../tools/codex_assets/f10_digit_mid_magnitude.py")
file(SHA256 "${source}" digest)
if(NOT digest STREQUAL "ba97f826409c1839ec97d56624389c06d1a663b72a77378e817aee4e30ad5b22")
    message(FATAL_ERROR "Measurement source changed")
endif()
file(READ "${source}" runner)
string(REPLACE [=[["c83ab97ae6388881478a2e5563861f7fbb3cf213eb6febe5373270070415f670","09cf896934d6de690b038458846fbbb297fc9eddf73a8e905bfe1e062a91f515"]]=]
               [=[["9c988853219c0f994760d8f15a3247f611b45b1aa2662139fe20e83f0f762f0a","4fb0881a30ffcec020a719bd85ff53c4c148671127ad47fc4337f09b05fba707"]]=] runner "${runner}")
file(WRITE "${OUT}/quarter.py" "${runner}")
